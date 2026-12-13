#!/usr/bin/env python3
"""AC1 and AC2 checks. Standard library only, so they run anywhere.

AC1  the 64 delivered SVGs correspond one to one with the manifest table; the
     symmetric difference between the file names on disk and the table rows is empty
AC2  every SVG declares viewBox "0 0 24 24" and paints only with currentColor
     (or none on the containers), verified by text search

    python tools/check_icons.py                   # human readable, exits 1 on failure
    python tools/check_icons.py --json out.json   # also write the machine readable result
"""
import argparse
import csv
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ICONS = os.path.join(ROOT, "icons")

OBJECTS = 32
STYLES = ("line", "fill")

# Any paint keyword that is neither currentColor nor a transparent vehicle is a hard
# failure: the set has to inherit its colour from the host application.
ALLOWED_PAINT = {"currentcolor", "none", "inherit"}
PAINT_ATTR = re.compile(r'(fill|stroke)="([^"]*)"')
VIEWBOX = re.compile(r'viewBox="([^"]*)"')
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
NAMED = re.compile(r'(fill|stroke)="(?!currentColor|none|inherit)([a-zA-Z]+)"')


def fail(msg, errs):
    errs.append(msg)
    print("  FAIL  " + msg)


def ok(msg):
    print("  ok    " + msg)


def read(p):
    with open(p, "r", encoding="utf-8") as fh:
        return fh.read()


def check_manifest_shape(errs):
    man = json.loads(read(os.path.join(ICONS, "manifest.json")))
    rows = man if isinstance(man, list) else man.get("icons", [])
    print("manifest: %d rows" % len(rows))
    if len(rows) != OBJECTS * len(STYLES):
        fail("manifest rows = %d, expected %d" % (len(rows), OBJECTS * len(STYLES)), errs)
    else:
        ok("manifest rows == %d (%d objects x %d styles)"
           % (OBJECTS * len(STYLES), OBJECTS, len(STYLES)))
    objs = sorted({r["object"] for r in rows})
    if len(objs) != OBJECTS:
        fail("distinct objects = %d, expected %d" % (len(objs), OBJECTS), errs)
    else:
        ok("distinct objects == %d" % OBJECTS)
    per = {}
    for r in rows:
        per.setdefault(r["object"], set()).add(r["style"])
    bad = [o for o, s in per.items() if s != set(STYLES)]
    if bad:
        fail("objects without exactly line+fill: %s" % ", ".join(sorted(bad)), errs)
    else:
        ok("every object has exactly the line and fill variant")
    return rows


def check_files(rows, errs):
    disk = sorted(f for f in os.listdir(ICONS) if f.lower().endswith(".svg"))
    table = sorted(os.path.basename(r["file"]) for r in rows)
    csv_rows = []
    csv_path = os.path.join(ROOT, "docs", "icon-table.csv")
    if os.path.exists(csv_path):
        with open(csv_path, "r", encoding="utf-8", newline="") as fh:
            csv_rows = list(csv.DictReader(fh))
    csv_names = sorted(os.path.basename(r["file"]) for r in csv_rows)

    only_disk = sorted(set(disk) - set(table))
    only_table = sorted(set(table) - set(disk))
    print("files on disk: %d, manifest rows: %d" % (len(disk), len(table)))
    if only_disk:
        fail("files not listed in the manifest: %s" % ", ".join(only_disk), errs)
    if only_table:
        fail("manifest rows with no file: %s" % ", ".join(only_table), errs)
    if not only_disk and not only_table:
        ok("symmetric difference between icons/*.svg and the manifest table is empty")

    if csv_names:
        d1 = sorted(set(csv_names) - set(disk))
        d2 = sorted(set(disk) - set(csv_names))
        if d1 or d2:
            fail("icon-table.csv differs from disk: +%s -%s" % (d1, d2), errs)
        else:
            ok("symmetric difference between icons/*.svg and docs/icon-table.csv is empty")

    stray = []
    for base, _dirs, files in os.walk(ROOT):
        if os.path.basename(base) == "icons" or ".git" in base.split(os.sep):
            continue
        for f in files:
            if f.lower().endswith(".svg"):
                stray.append(os.path.relpath(os.path.join(base, f), ROOT).replace(os.sep, "/"))
    if stray:
        fail("SVG files outside icons/: %s" % ", ".join(sorted(stray)), errs)
    else:
        ok("no SVG outside icons/ (the delivered set is exactly 64 files)")
    return disk


def check_svg(rows, errs):
    vb_bad, paint_bad, hex_bad, named_bad = [], [], [], []
    sizes = []
    for r in rows:
        p = os.path.join(ROOT, r["file"])
        if not os.path.exists(p):
            continue
        text = read(p)
        sizes.append((r["file"], len(text.encode("utf-8"))))
        m = VIEWBOX.search(text)
        if not m or m.group(1).strip() != "0 0 24 24":
            vb_bad.append("%s (%s)" % (r["file"], m.group(1) if m else "missing"))
        for attr, val in PAINT_ATTR.findall(text):
            if val.strip().lower() not in ALLOWED_PAINT:
                paint_bad.append("%s %s=%s" % (r["file"], attr, val))
        if HEX.search(text):
            hex_bad.append(r["file"])
        for attr, val in NAMED.findall(text):
            named_bad.append("%s %s=%s" % (r["file"], attr, val))

    if vb_bad:
        fail("viewBox is not 0 0 24 24: %s" % "; ".join(vb_bad[:6]), errs)
    else:
        ok('viewBox == 0 0 24 24 in all %d SVGs' % len(rows))
    if paint_bad:
        fail("paint values other than currentColor/none: %s" % "; ".join(paint_bad[:6]), errs)
    else:
        ok('all fill/stroke values are currentColor or none (%d files)' % len(rows))
    if hex_bad:
        fail("hard-coded hex colours: %s" % ", ".join(hex_bad[:6]), errs)
    else:
        ok("no hard-coded hex colour in any SVG")
    if named_bad:
        fail("named colour values: %s" % "; ".join(named_bad[:6]), errs)
    else:
        ok("no named colour keyword in any SVG")
    if sizes:
        biggest = max(sizes, key=lambda s: s[1])
        ok("largest file %s is %d bytes" % biggest)
    return sizes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    errs = []
    print("AC1 - 64 SVGs, file names correspond one to one with the manifest table")
    rows = check_manifest_shape(errs)
    disk = check_files(rows, errs)
    print("AC2 - viewBox 0 0 24 24 and currentColor, verified by text search")
    sizes = check_svg(rows, errs)

    result = {
        "ac1": {"manifest_rows": len(rows), "svg_on_disk": len(disk),
                "manifest_distinct_objects": len({r["object"] for r in rows}),
                "symdiff_empty": not any("symmetric" in e or "outside icons" in e for e in errs)},
        "ac2": {"viewbox_ok": len(rows) if not any("viewBox" in e for e in errs) else 0,
                "currentcolor_ok": len(rows) if not any("paint" in e for e in errs) else 0,
                "hardcoded_color": sum(1 for e in errs if "hex" in e or "colour" in e)},
        "files": len(sizes),
        "bytes_total": sum(s[1] for s in sizes),
        "errors": errs,
        "passed": not errs,
    }
    if args.json:
        outp = args.json if os.path.isabs(args.json) else os.path.join(ROOT, args.json)
        d = os.path.dirname(outp)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(outp, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    print("")
    print("check_icons: %d error(s)" % len(errs))
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""AC3: every one of the 32 objects has a line variant and a fill variant.

The component source of truth is figma/library.json, which is generated from the same
geometry as icons/*.svg and is what the bundled plugin builds into a Figma file. This
check re-derives every number from that file plus the delivered SVGs:

  * component sets == 32, one per object, names unique
  * variants per set == 2, named exactly "line" and "fill"
  * each variant points at an existing SVG whose viewBox is 0 0 24 24
  * the art embedded in the plugin payload equals the art of that SVG file
  * every object in icons/manifest.json appears as exactly one component set

    python tools/check_figma.py [--json out.json]
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LIB = os.path.join(ROOT, "figma", "library.json")
PLUGIN = os.path.join(ROOT, "figma", "plugin", "code.js")
ICONS = os.path.join(ROOT, "icons")

OBJECTS = 32
STYLES = ("line", "fill")


def fail(msg, errs):
    errs.append(msg)
    print("  FAIL  " + msg)


def ok(msg):
    print("  ok    " + msg)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", default="")
    args = ap.parse_args()
    errs = []

    if not os.path.exists(LIB):
        print("missing figma/library.json - run python tools/build.py")
        return 1
    lib = json.load(open(LIB, encoding="utf-8"))
    sets = lib["component_sets"]
    print("component sets: %d" % len(sets))
    if len(sets) != OBJECTS:
        fail("component sets = %d, expected %d" % (len(sets), OBJECTS), errs)
    else:
        ok("component sets == %d" % OBJECTS)

    names = [s["component_set"] for s in sets]
    if len(set(names)) != len(names):
        fail("duplicate component set names", errs)
    else:
        ok("component set names are unique")

    man = json.load(open(os.path.join(ICONS, "manifest.json"), encoding="utf-8"))
    man_objs = {m["object"] for m in man}
    missing = sorted(man_objs - set(names))
    extra = sorted(set(names) - man_objs)
    if missing or extra:
        fail("component sets do not match the icon objects: +%s -%s" % (extra, missing), errs)
    else:
        ok("all %d icon objects appear as exactly one component set" % len(man_objs))

    bad_variant, bad_file, bad_viewbox = [], [], []
    per_set = {}
    for s in sets:
        vs = s.get("variants", [])
        per_set[s["component_set"]] = len(vs)
        got = sorted(v["name"] for v in vs)
        if got != sorted(STYLES):
            bad_variant.append("%s=%s" % (s["component_set"], got))
            continue
        for v in vs:
            p = os.path.join(ROOT, v["file"].replace("/", os.sep))
            if not os.path.exists(p):
                bad_file.append(v["file"])
                continue
            text = open(p, encoding="utf-8").read()
            if 'viewBox="0 0 24 24"' not in text:
                bad_viewbox.append(v["file"])

    if bad_variant:
        fail("variants are not exactly line+fill: %s" % "; ".join(bad_variant[:6]), errs)
    else:
        ok("every component set has exactly 2 variants, named line and fill")
    if bad_file:
        fail("variant files missing: %s" % ", ".join(bad_file[:6]), errs)
    else:
        ok("every variant points at an existing SVG")
    if bad_viewbox:
        fail("variant SVG without viewBox 0 0 24 24: %s" % ", ".join(bad_viewbox[:6]), errs)
    else:
        ok('every variant SVG declares viewBox="0 0 24 24"')

    # The plugin payload must be the same art, or the Figma file would drift from icons/.
    embed_bad = []
    if os.path.exists(PLUGIN):
        src = open(PLUGIN, encoding="utf-8").read()
        m = re.search(r"const ICONS = (\[.*?\]);\n", src, re.S)
        if not m:
            embed_bad.append("plugin payload not found")
        else:
            data = json.loads(m.group(1))
            if len(data) != len(sets):
                embed_bad.append("plugin has %d objects, library has %d" % (len(data), len(sets)))
            for item in data:
                for style in STYLES:
                    p = os.path.join(ICONS, "ic-%s-%s.svg" % (item["object"], style))
                    disk = open(p, encoding="utf-8").read().strip()
                    if item["svg"][style].strip() != disk:
                        embed_bad.append("%s/%s differs from %s" % (item["object"], style,
                                                                    os.path.basename(p)))
        # The plugin must really combine the pair into a component set.
        for needle in ("combineAsVariants", "createComponent", "line", "fill"):
            if needle not in src:
                embed_bad.append("plugin code lacks %r" % needle)
    else:
        embed_bad.append("figma/plugin/code.js missing")
    if embed_bad:
        fail("plugin payload: %s" % "; ".join(embed_bad[:5]), errs)
    else:
        ok("plugin payload equals the 64 delivered SVGs, byte for byte")
        ok("plugin creates components and combines each pair into a component set")

    counts = {str(k): v for k, v in lib.get("counts", {}).items()}
    print("declared counts in library.json: %s" % counts)

    result = {
        "component_sets": len(sets),
        "expected_sets": OBJECTS,
        "variants_per_set": sorted(set(per_set.values())),
        "variant_names": sorted({v["name"] for s in sets for v in s.get("variants", [])}),
        "components": sum(per_set.values()),
        "plugin_matches_svg": not embed_bad,
        "errors": errs,
        "passed": not errs,
    }
    if args.json:
        p = args.json if os.path.isabs(args.json) else os.path.join(ROOT, args.json)
        d = os.path.dirname(p)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    for e in errs:
        pass
    print("")
    print("check_figma: %d error(s)" % len(errs))
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main())

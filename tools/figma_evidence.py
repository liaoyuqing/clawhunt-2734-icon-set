#!/usr/bin/env python3
"""Validate, ingest and hash the REAL Figma Desktop evidence produced by the lead.

The Figma run itself is done by the lead in Figma Desktop (never by this repository).
This tool only takes the handoff directory (default ../../../figma-real next to the repo),
checks the artifacts, copies them into evidence/figma/ and writes the hash manifest
evidence/figma/evidence.json. It never creates or edits a .fig, a screenshot or a report.

    python tools/figma_evidence.py ingest --from <figma-real dir>
    python tools/figma_evidence.py check                 # same checks against evidence/figma/

Required handoff files (names fixed, bytes copied verbatim):
    clawhunt-2734-icon-library.fig
    figma-verify-report.json
    figma-page-overview.png
    figma-assets-panel.png
    figma-variant-detail.png
Optional:
    figma-builder-success.png
    notes.txt
"""
import argparse
import datetime
import hashlib
import io
import json
import os
import re
import shutil
import struct
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LIB_PATH = os.path.join(ROOT, "figma", "library.json")
EVIDENCE_DIR = os.path.join(ROOT, "evidence", "figma")
EVIDENCE_JSON = os.path.join(EVIDENCE_DIR, "evidence.json")

FIG_NAME = "clawhunt-2734-icon-library.fig"
REPORT_NAME = "figma-verify-report.json"
REQUIRED_SHOTS = [
    ("page-overview", "figma-page-overview.png"),
    ("assets-panel", "figma-assets-panel.png"),
    ("variant-detail", "figma-variant-detail.png"),
]
OPTIONAL_SHOTS = [
    ("builder-success", "figma-builder-success.png"),
]
NOTES_NAME = "notes.txt"
NOTES_STORED = "run-notes.txt"

REPORT_SCHEMA = "clawhunt-figma-verify/1"
REPORT_PLUGIN = "clawhunt-2734-icon-verifier"
EVIDENCE_SCHEMA = "clawhunt-figma-evidence/1"
PAGE_NAME = "图标组件"
ART_TYPES = ("VECTOR", "ELLIPSE", "RECTANGLE", "POLYGON", "STAR", "LINE", "BOOLEAN_OPERATION")


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def read_json(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def validate_report(report, lib=None):
    """Return (errors, stats) for a report produced inside Figma by the verifier plugin.

    This re-derives the AC3 structure from the raw fields of the report; it does not trust
    report.summary alone.
    """
    if lib is None:
        lib = read_json(LIB_PATH)
    errs = []
    stats = {}

    def err(msg):
        errs.append(msg)

    if not isinstance(report, dict):
        return ["report is not a JSON object"], stats
    if report.get("fatalError"):
        err("report carries fatalError: %s" % str(report.get("fatalError"))[:200])
    if report.get("schema") != REPORT_SCHEMA:
        err("report schema is %r, expected %r" % (report.get("schema"), REPORT_SCHEMA))
    if report.get("plugin") != REPORT_PLUGIN:
        err("report plugin is %r, expected %r" % (report.get("plugin"), REPORT_PLUGIN))
    gen = report.get("generatedAt")
    try:
        if not isinstance(gen, str) or not gen:
            raise ValueError("empty")
        parsed = datetime.datetime.fromisoformat(gen.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            raise ValueError("no timezone")
        stats["generatedAt"] = gen
    except (ValueError, TypeError) as e:
        err("generatedAt is not an ISO timestamp with timezone: %r (%s)" % (gen, e))

    issues = report.get("issues")
    if not isinstance(issues, list):
        err("report issues is not a list")
    elif issues:
        err("verifier reported issues: %s" % "; ".join(str(x) for x in issues[:6]))
    stats["verifier_issues"] = len(issues) if isinstance(issues, list) else None

    page_count = report.get("pageCount")
    page_names = report.get("pageNames")
    stats["pageCount"] = page_count
    stats["pageNames"] = page_names
    if not isinstance(page_names, list) or not all(isinstance(x, str) for x in page_names):
        err("report pageNames is not a list of strings")
    else:
        if page_names.count(PAGE_NAME) != 1:
            err("expected exactly one page named %s, report has %d in %r" % (PAGE_NAME, page_names.count(PAGE_NAME), page_names))
    if not isinstance(page_count, int) or page_count < 1:
        err("pageCount is not a positive integer: %r" % (page_count,))

    icon_page = report.get("iconPage")
    if not isinstance(icon_page, dict):
        err("report has no iconPage object")
        return errs, stats
    if icon_page.get("name") != PAGE_NAME:
        err("iconPage.name is %r, expected %r" % (icon_page.get("name"), PAGE_NAME))

    top = icon_page.get("topLevelTypes") or {}
    stats["topLevelTypes"] = top
    if top != {"COMPONENT_SET": 32}:
        err("icon page top-level node types are %r, expected exactly {'COMPONENT_SET': 32}" % (top,))

    sets = icon_page.get("componentSets")
    if not isinstance(sets, list):
        err("iconPage.componentSets is not a list")
        return errs, stats
    if icon_page.get("componentSetCount") != len(sets):
        err("componentSetCount %r != len(componentSets) %d" % (icon_page.get("componentSetCount"), len(sets)))
    stats["componentSets"] = len(sets)

    expected_names = [s["component_set"] for s in lib["component_sets"]]
    actual_names = [s.get("name") if isinstance(s, dict) else None for s in sets]
    if len(set(actual_names)) != len(actual_names):
        err("component set names are not unique")
    missing = sorted(set(expected_names) - set(actual_names))
    extra = sorted(x for x in set(actual_names) - set(expected_names) if x is not None)
    if missing or extra:
        err("component set names differ from model: missing=%r extra=%r" % (missing, extra))
    if icon_page.get("componentSetNames") != actual_names:
        err("componentSetNames is inconsistent with componentSets")

    by_name = {}
    for s in sets:
        if isinstance(s, dict):
            by_name[s.get("name")] = s
    total_components = 0
    desc_ok = 0
    for spec in lib["component_sets"]:
        name = spec["component_set"]
        s = by_name.get(name)
        if s is None:
            continue
        if s.get("type") != "COMPONENT_SET":
            err("%s: reported type is %r" % (name, s.get("type")))
        desc = s.get("description")
        if isinstance(desc, str) and spec["usage"] in desc:
            desc_ok += 1
        else:
            err("%s: description does not carry the usage text (got %r)" % (name, str(desc)[:60]))

        props = s.get("variantGroupProperties")
        if not isinstance(props, dict):
            err("%s: variantGroupProperties missing or not an object: %r" % (name, props))
        else:
            if sorted(props.keys()) != ["Style"]:
                err("%s: variant property keys are %r, expected ['Style']" % (name, sorted(props.keys())))
            style = props.get("Style")
            vals = style.get("values") if isinstance(style, dict) else None
            if not isinstance(vals, list) or sorted(vals) != ["Fill", "Line"]:
                err("%s: variantGroupProperties.Style.values is %r, expected Fill and Line" % (name, vals))

        kids = s.get("children")
        if not isinstance(kids, list) or len(kids) != 2:
            err("%s: has %r variant children, expected 2" % (name, len(kids) if isinstance(kids, list) else kids))
            continue
        if not all(isinstance(c, dict) and c.get("type") == "COMPONENT" for c in kids):
            err("%s: children are not both COMPONENT nodes" % name)
            continue
        total_components += len(kids)
        vnames = sorted(c.get("name") for c in kids)
        if vnames != ["Style=Fill", "Style=Line"]:
            err("%s: variant node names are %r, expected Style=Line and Style=Fill" % (name, vnames))
        for c in kids:
            label = "%s/%s" % (name, c.get("name"))
            if c.get("width") != 24 or c.get("height") != 24:
                err("%s: size is %rx%r, expected 24x24" % (label, c.get("width"), c.get("height")))
            if c.get("visible") is not True:
                err("%s: visible is %r, expected true" % (label, c.get("visible")))
            dt = c.get("descendantTypes")
            art = 0
            if isinstance(dt, dict):
                art = sum(int(dt.get(k, 0) or 0) for k in ART_TYPES)
            if art < 1:
                err("%s: no vector-like artwork descendants (descendantTypes=%r)" % (label, dt))
            ps = c.get("paintedShapes")
            if not isinstance(ps, (int, float)) or ps < 1:
                err("%s: paintedShapes is %r, expected at least 1 visible painted shape" % (label, ps))
    stats["components"] = total_components
    stats["descriptions_with_usage"] = desc_ok
    if len(sets) != 32:
        err("component set count is %d, expected 32" % len(sets))
    if total_components != 64:
        err("component count is %d, expected 64" % total_components)

    summary = report.get("summary")
    if not isinstance(summary, dict):
        err("report summary missing")
    else:
        stats["summary"] = summary
        if summary.get("componentSets") != 32:
            err("summary.componentSets is %r, expected 32" % summary.get("componentSets"))
        if summary.get("components") != 64:
            err("summary.components is %r, expected 64" % summary.get("components"))
        if summary.get("variantProperty") != "Style":
            err("summary.variantProperty is %r, expected 'Style'" % summary.get("variantProperty"))
        if summary.get("variantValues") != ["Line", "Fill"]:
            err("summary.variantValues is %r, expected ['Line','Fill']" % summary.get("variantValues"))
        if summary.get("pass") is not True:
            err("summary.pass is %r, expected true" % summary.get("pass"))
    return errs, stats


def validate_fig_bytes(data):
    """Plausibility check of a real Figma local copy. Returns (errors, info)."""
    errs = []
    info = {"bytes": len(data), "sha256": sha256_bytes(data)}
    if len(data) < 4096:
        errs.append(".fig is only %d bytes, too small to be a saved Figma file" % len(data))
    if data[:60].lower().startswith(b"version https://git-lfs") or data[:100].lstrip().startswith(b"git-lfs"):
        errs.append(".fig is a Git LFS pointer, not the binary file")
    if data[:8] == b"fig-kiwi":
        info["container"] = "fig-kiwi"
    elif data[:4] == b"PK\x03\x04":
        info["container"] = "zip"
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                names = sorted(z.namelist())
                info["container_entries"] = names
                if "canvas.fig" not in names:
                    errs.append("zip .fig has no canvas.fig entry: %r" % names[:10])
                elif not any(n.startswith("canvas") for n in names):
                    errs.append("zip .fig has no canvas entries")
        except zipfile.BadZipFile as e:
            errs.append(".fig starts like a zip but is not a valid archive: %s" % e)
    else:
        info["container"] = "unknown"
        errs.append(".fig magic is neither fig-kiwi nor a zip archive (first bytes %s)" % data[:12].hex())
    return errs, info


def png_info(data):
    errs = []
    info = {"bytes": len(data), "sha256": sha256_bytes(data)}
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        errs.append("not a PNG file (bad signature)")
        return errs, info
    if len(data) < 33 or data[12:16] != b"IHDR":
        errs.append("PNG has no IHDR header")
        return errs, info
    w, h = struct.unpack(">II", data[16:24])
    info["width"] = w
    info["height"] = h
    if data[-12:].find(b"IEND") == -1:
        errs.append("PNG does not end with an IEND chunk (truncated?)")
    if w < 640 or h < 360:
        errs.append("PNG is only %dx%d, expected at least 640x360 for a real Figma desktop screenshot" % (w, h))
    if len(data) < 15000:
        errs.append("PNG is only %d bytes, too small for a real desktop screenshot" % len(data))
    return errs, info


def decode_notes(data):
    for enc in ("utf-8-sig", "utf-16", "gb18030"):
        try:
            text = data.decode(enc)
            if "\x00" in text:
                continue
            return text.replace("\r\n", "\n").replace("\r", "\n")
        except UnicodeDecodeError:
            continue
    return None


# Public run-notes.txt is a derived copy. These substitutions only touch the copy written to
# evidence/figma/run-notes.txt; the handoff notes.txt is read once and never rewritten.
NOTES_SANITIZE_RULES = [
    # Figma Desktop 126.12.8 (installed at <drive>:\Users\<name>\...\Figma\app-126.12.8)
    (re.compile(r"Figma Desktop (\d+(?:\.\d+)*) \(installed at [A-Za-z]:[^)]*\)"),
     r"Figma Desktop \1 on a Windows workstation"),
    # <drive>:\...\repo\figma\plugin|verify\manifest.json -> repository-relative path
    (re.compile(r"(?:[A-Za-z]:)?[^\s,;()]*?repo[\\/]+figma[\\/]+(plugin|verify)[\\/]+manifest\.json", re.I),
     r"figma/\1/manifest.json in the repository"),
    # (outside repo, tools\_tmp\<helper>) -> neutral description
    (re.compile(r"\(outside repo, tools[\\/]+_tmp[\\/]+[^)]*\)"), "(outside the repository)"),
    (re.compile(r"tools[\\/]+_tmp[\\/]+[^\s),;]+"), "a temporary helper outside the repository"),
    # Operator role and unrelated operator-side ticket references are not public facts.
    (re.compile(r"\bby lead\b"), "by the delivery operator"),
    (re.compile(r"\bthe earlier #\d+ document\b"), "other work documents"),
    # Any other drive-letter or UNC path that slipped through becomes a neutral description.
    (re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/][^\s,;()]*"), "a workstation-local path"),
    (re.compile(r"\\\\[^\s,;()]+"), "a workstation-local network path"),
]

# Defect scan for the public copy. These are deliberately generic so a future re-ingest cannot
# silently publish workstation paths or operator-side identifiers again.
NOTES_LEAK_PATTERNS = [
    ("a Windows drive path", re.compile(r"(?<![A-Za-z])[A-Za-z]:[\\/]")),
    ("a UNC path", re.compile(r"\\\\[^\s]")),
    ("an internal workspace/temp path", re.compile(r"tools[\\/]+_tmp|\bdelivery[\\/]+work[\\/]", re.I)),
    ("a user account path", re.compile(r"\bUsers[\\/]+[^\\/\s]+", re.I)),
    ("an operator role", re.compile(r"\bby (?:the )?lead\b", re.I)),
    ("another ticket reference", re.compile(r"#\d{3,}\b")),
]


def sanitize_notes(text):
    """Return the neutral public version of decoded operator notes (input is not modified)."""
    out = text.replace("\r\n", "\n").replace("\r", "\n")
    for pattern, replacement in NOTES_SANITIZE_RULES:
        out = pattern.sub(replacement, out)
    return out


def notes_leaks(text):
    """Names of sensitive patterns still present in a public notes copy."""
    return [label for label, pattern in NOTES_LEAK_PATTERNS if pattern.search(text)]


def validate_handoff(src_dir, check_notes=True):
    """Validate figma-real/ before ingest. Returns (errors, info, report_obj)."""
    errs = []
    info = {}
    report = None
    lib = read_json(LIB_PATH)

    def path_of(name):
        return os.path.join(src_dir, name)

    # .fig
    fp = path_of(FIG_NAME)
    if not os.path.isfile(fp):
        errs.append("missing %s" % FIG_NAME)
    else:
        with open(fp, "rb") as fh:
            data = fh.read()
        e, fi = validate_fig_bytes(data)
        errs.extend(".fig: " + x for x in e)
        info["fig"] = fi

    # report
    rp = path_of(REPORT_NAME)
    if not os.path.isfile(rp):
        errs.append("missing %s" % REPORT_NAME)
    else:
        with open(rp, "rb") as fh:
            raw = fh.read()
        try:
            report = json.loads(raw.decode("utf-8-sig"))
        except (UnicodeDecodeError, ValueError) as e:
            errs.append("report is not valid UTF-8 JSON: %s" % e)
        if report is not None:
            e, st = validate_report(report, lib)
            errs.extend("report: " + x for x in e)
            info["report"] = {"file": REPORT_NAME, "sha256": sha256_bytes(raw), "bytes": len(raw),
                              "generatedAt": st.get("generatedAt"), "plugin": report.get("plugin"),
                              "apiVersion": report.get("apiVersion"),
                              "issues": st.get("verifier_issues")}
            info["report_stats"] = st

    # screenshots
    shots = []
    hashes = {}
    for role, name in REQUIRED_SHOTS:
        p = path_of(name)
        if not os.path.isfile(p):
            errs.append("missing %s (%s)" % (name, role))
            continue
        with open(p, "rb") as fh:
            data = fh.read()
        e, pi = png_info(data)
        errs.extend("%s: %s" % (name, x) for x in e)
        if pi.get("sha256") in hashes:
            errs.append("%s is byte-identical to %s; each screenshot must show its own view" % (name, hashes[pi["sha256"]]))
        hashes[pi.get("sha256")] = name
        pi.update({"role": role, "file": name})
        shots.append(pi)
    info["screenshots"] = shots

    optional = []
    for role, name in OPTIONAL_SHOTS:
        p = path_of(name)
        if os.path.isfile(p):
            with open(p, "rb") as fh:
                data = fh.read()
            e, pi = png_info(data)
            if e:
                errs.extend("optional %s: %s" % (name, x) for x in e)
            else:
                pi.update({"role": role, "file": name})
                optional.append(pi)
    info["optional_screenshots"] = optional

    np = path_of(NOTES_NAME)
    if os.path.isfile(np):
        with open(np, "rb") as fh:
            raw = fh.read()
        text = decode_notes(raw)
        if text is None:
            errs.append("notes.txt is not decodable text")
        else:
            published = sanitize_notes(text)
            published_bytes = published.encode("utf-8")
            leaks = notes_leaks(published)
            if leaks:
                errs.append("notes.txt cannot be sanitized for publication; still contains: %s" % ", ".join(leaks))
            info["notes"] = {"file": NOTES_STORED, "source_name": NOTES_NAME,
                             "sha256": sha256_bytes(published_bytes), "bytes": len(published_bytes),
                             "source_bytes": len(raw), "source_sha256": sha256_bytes(raw),
                             "sanitized": not leaks}

    info["page"] = PAGE_NAME
    info["summary"] = {"componentSets": 32, "components": 64, "variantProperty": "Style", "variantValues": ["Line", "Fill"]}
    return errs, info, report


def build_manifest(info):
    report = dict(info["report"])
    report.pop("issues", None)
    shots = []
    for s in info["screenshots"]:
        shots.append({k: s[k] for k in ("role", "file", "sha256", "bytes", "width", "height")})
    optional = []
    for s in info.get("optional_screenshots", []):
        optional.append({k: s[k] for k in ("role", "file", "sha256", "bytes", "width", "height")})
    fig = {k: info["fig"][k] for k in ("file", "sha256", "bytes", "container") if k in info["fig"]}
    fig["file"] = FIG_NAME
    if "container_entries" in info["fig"]:
        fig["container_entries"] = info["fig"]["container_entries"]
    manifest = {
        "schema": EVIDENCE_SCHEMA,
        "origin": "Produced by the delivery operator in Figma Desktop with the local plugins in figma/plugin and figma/verify. Binary originals (.fig, verifier report, screenshots) are copied here byte-for-byte by tools/figma_evidence.py; run-notes.txt is an LF-normalized, sanitized public copy of the operator notes.",
        "page": PAGE_NAME,
        "summary": info["summary"],
        "fig": fig,
        "report": report,
        "screenshots": shots,
        "optional_screenshots": optional,
    }
    if "notes" in info:
        manifest["notes_file"] = NOTES_STORED
        manifest["notes"] = info["notes"]
    return manifest


def cmd_ingest(args):
    src = os.path.abspath(args.source)
    if not os.path.isdir(src):
        print("INGEST FAIL: handoff directory not found: %s" % src)
        return 1
    errs, info, report = validate_handoff(src)
    if errs:
        print("INGEST REFUSED: %d problem(s) in the handoff:" % len(errs))
        for e in errs:
            print("  - " + e)
        return 1
    os.makedirs(EVIDENCE_DIR, exist_ok=True)
    for role, name in REQUIRED_SHOTS:
        shutil.copyfile(os.path.join(src, name), os.path.join(EVIDENCE_DIR, name))
    for role, name in OPTIONAL_SHOTS:
        p = os.path.join(src, name)
        if os.path.isfile(p):
            shutil.copyfile(p, os.path.join(EVIDENCE_DIR, name))
    shutil.copyfile(os.path.join(src, FIG_NAME), os.path.join(EVIDENCE_DIR, FIG_NAME))
    shutil.copyfile(os.path.join(src, REPORT_NAME), os.path.join(EVIDENCE_DIR, REPORT_NAME))
    if "notes" in info:
        with open(os.path.join(src, NOTES_NAME), "rb") as fh:
            raw = fh.read()
        text = decode_notes(raw)
        published = sanitize_notes(text)
        with open(os.path.join(EVIDENCE_DIR, NOTES_STORED), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(published)
    manifest = build_manifest(info)
    with open(EVIDENCE_JSON, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print("ingested real Figma evidence into evidence/figma/")
    print("  page: %s" % manifest["page"])
    print("  component sets: %d, components: %d, variant property: %s = %s" % (
        manifest["summary"]["componentSets"], manifest["summary"]["components"],
        manifest["summary"]["variantProperty"], "/".join(manifest["summary"]["variantValues"])))
    print("  .fig: %d bytes, sha256 %s, container %s" % (manifest["fig"]["bytes"], manifest["fig"]["sha256"], manifest["fig"]["container"]))
    for s in manifest["screenshots"]:
        print("  screenshot %-14s %s  %dx%d  %d bytes  sha256 %s" % (s["role"], s["file"], s["width"], s["height"], s["bytes"], s["sha256"]))
    for s in manifest.get("optional_screenshots", []):
        print("  optional   %-14s %s  %dx%d  %d bytes  sha256 %s" % (s["role"], s["file"], s["width"], s["height"], s["bytes"], s["sha256"]))
    print("  report generatedAt: %s" % manifest["report"].get("generatedAt"))
    print("  report sha256: %s" % manifest["report"]["sha256"])
    if manifest.get("notes_file"):
        n = manifest.get("notes") or {}
        print("  notes (sanitized public copy): %s, %d bytes, sha256 %s" % (manifest["notes_file"], n.get("bytes", 0), n.get("sha256", "")))
    print("wrote evidence/figma/evidence.json")
    return 0


def cmd_check(args):
    if not os.path.isfile(EVIDENCE_JSON):
        print("SKIP: real Figma evidence not yet ingested (evidence/figma/evidence.json is absent).")
        print("      Run tools/figma_evidence.py ingest --from <figma-real dir> after the lead's Figma Desktop run.")
        return 3
    errs = []
    try:
        manifest = read_json(EVIDENCE_JSON)
    except (OSError, ValueError) as e:
        print("FAIL: evidence/figma/evidence.json unreadable: %s" % e)
        return 1
    if manifest.get("schema") != EVIDENCE_SCHEMA:
        errs.append("evidence manifest schema is %r" % manifest.get("schema"))
    if manifest.get("page") != PAGE_NAME:
        errs.append("evidence manifest page is %r" % manifest.get("page"))
    expected_summary = {"componentSets": 32, "components": 64, "variantProperty": "Style", "variantValues": ["Line", "Fill"]}
    if manifest.get("summary") != expected_summary:
        errs.append("evidence summary is %r" % manifest.get("summary"))

    def check_file(entry, label):
        name = entry.get("file")
        if not isinstance(name, str) or os.path.basename(name) != name:
            errs.append("%s: unsafe or missing file name %r" % (label, name))
            return None
        p = os.path.join(EVIDENCE_DIR, name)
        if not os.path.isfile(p):
            errs.append("%s: missing file evidence/figma/%s" % (label, name))
            return None
        with open(p, "rb") as fh:
            data = fh.read()
        if len(data) != entry.get("bytes"):
            errs.append("%s: byte count %d != manifest %r" % (name, len(data), entry.get("bytes")))
        if sha256_bytes(data) != entry.get("sha256"):
            errs.append("%s: sha256 does not match evidence.json" % name)
        return data

    # .fig
    fig = manifest.get("fig") or {}
    data = check_file(fig, ".fig")
    if data is not None:
        e, fi = validate_fig_bytes(data)
        errs.extend(".fig: " + x for x in e)
        if fi.get("container") != fig.get("container"):
            errs.append(".fig container %r != manifest %r" % (fi.get("container"), fig.get("container")))
        if not e:
            print("  ok    .fig %s: %d bytes, container %s, sha256 matches" % (FIG_NAME, fi["bytes"], fi["container"]))
            if "container_entries" in fig:
                print("        container entries: %s" % ", ".join(fig["container_entries"][:8]))

    # report
    rep = manifest.get("report") or {}
    rdata = check_file(rep, "report")
    report_obj = None
    if rdata is not None:
        try:
            report_obj = json.loads(rdata.decode("utf-8-sig"))
        except (UnicodeDecodeError, ValueError) as e:
            errs.append("report JSON invalid: %s" % e)
        if report_obj is not None:
            lib = read_json(LIB_PATH)
            e, st = validate_report(report_obj, lib)
            errs.extend("report: " + x for x in e)
            if st.get("generatedAt") != rep.get("generatedAt"):
                errs.append("report generatedAt %r != manifest %r" % (st.get("generatedAt"), rep.get("generatedAt")))
            if not e:
                print("  ok    verifier report: page %s; %d component sets; %d components; Style = Line | Fill; no issues" % (
                    PAGE_NAME, st.get("componentSets", 0), st.get("components", 0)))
                print("        generatedAt %s; all %d sets carry their usage description" % (st.get("generatedAt"), st.get("descriptions_with_usage", 0)))
                print("        pageCount=%r pageNames=%r topLevelTypes=%r" % (st.get("pageCount"), st.get("pageNames"), st.get("topLevelTypes")))

    # screenshots
    shots = manifest.get("screenshots")
    if not isinstance(shots, list) or len(shots) != len(REQUIRED_SHOTS):
        errs.append("manifest screenshots list should have %d entries" % len(REQUIRED_SHOTS))
    else:
        roles = [s.get("role") for s in shots]
        if roles != [r for r, _ in REQUIRED_SHOTS]:
            errs.append("manifest screenshot roles %r unexpected" % roles)
        hashes = set()
        for s in shots:
            d = check_file(s, "screenshot " + str(s.get("role")))
            if d is None:
                continue
            e, pi = png_info(d)
            errs.extend("%s: %s" % (s.get("file"), x) for x in e)
            if [pi.get("width"), pi.get("height")] != [s.get("width"), s.get("height")]:
                errs.append("%s: dimensions %rx%r != manifest %rx%r" % (s.get("file"), pi.get("width"), pi.get("height"), s.get("width"), s.get("height")))
            if pi.get("sha256") in hashes:
                errs.append("%s duplicates another screenshot's bytes" % s.get("file"))
            hashes.add(pi.get("sha256"))
            if not e and [pi.get("width"), pi.get("height")] == [s.get("width"), s.get("height")]:
                print("  ok    screenshot %-14s %s: %dx%d, %d bytes, sha256 matches" % (s.get("role"), s.get("file"), pi["width"], pi["height"], pi["bytes"]))
    for s in manifest.get("optional_screenshots", []) or []:
        d = check_file(s, "optional screenshot")
        if d is not None:
            e, pi = png_info(d)
            errs.extend("optional %s: %s" % (s.get("file"), x) for x in e)
            if [pi.get("width"), pi.get("height")] != [s.get("width"), s.get("height")]:
                errs.append("optional %s: dimensions differ from manifest" % s.get("file"))
            if not e:
                print("  ok    optional screenshot %-14s %s: %dx%d, sha256 matches" % (s.get("role"), s.get("file"), pi["width"], pi["height"]))
    # Public run notes: hash/byte match plus a leak scan of the sanitized copy.
    notes = manifest.get("notes") or {}
    if manifest.get("notes_file") or notes:
        if not isinstance(notes, dict) or not notes:
            errs.append("notes manifest entry missing; run tools/figma_evidence.py ingest again to record the sanitized public copy hash")
        else:
            if notes.get("file") != manifest.get("notes_file", NOTES_STORED):
                errs.append("notes file name %r does not match notes_file %r" % (notes.get("file"), manifest.get("notes_file")))
            ndata = check_file(notes, "notes")
            if ndata is not None:
                notes_errs = []
                try:
                    ntext = ndata.decode("utf-8")
                except UnicodeDecodeError as e:
                    notes_errs.append("notes is not UTF-8: %s" % e)
                    ntext = None
                if ntext is not None:
                    for leak in notes_leaks(ntext):
                        notes_errs.append("public run notes contain %s" % leak)
                    if notes.get("sanitized") is not True:
                        notes_errs.append("notes manifest does not mark the public copy sanitized")
                    if not notes_errs:
                        print("  ok    notes %s: %d bytes, sha256 matches, sanitized public copy (no local paths or operator ids)" % (notes["file"], len(ndata)))
                errs.extend("notes: " + x for x in notes_errs)

    result = {
        "status": "PASS" if not errs else "FAIL",
        "passed": not errs,
        "page": manifest.get("page"),
        "component_sets": (manifest.get("summary") or {}).get("componentSets"),
        "components": (manifest.get("summary") or {}).get("components"),
        "variant_property": (manifest.get("summary") or {}).get("variantProperty"),
        "variant_values": (manifest.get("summary") or {}).get("variantValues"),
        "fig": manifest.get("fig"),
        "report_generated_at": rep.get("generatedAt"),
        "report_sha256": rep.get("sha256"),
        "screenshots": manifest.get("screenshots"),
        "notes": manifest.get("notes"),
        "errors": errs,
    }
    if args.json:
        p = args.json if os.path.isabs(args.json) else os.path.join(ROOT, args.json)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            json.dump(result, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
    print("")
    if errs:
        for e in errs:
            print("  FAIL  " + e)
        print("check_figma_real: %d error(s)" % len(errs))
        return 1
    print("check_figma_real: 0 error(s) - real Figma Desktop evidence present and consistent with the model")
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_ing = sub.add_parser("ingest")
    p_ing.add_argument("--from", dest="source", required=True, help="figma-real handoff directory")
    p_ing.set_defaults(func=cmd_ingest)
    p_chk = sub.add_parser("check")
    p_chk.add_argument("--json", default="")
    p_chk.set_defaults(func=cmd_check)
    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())

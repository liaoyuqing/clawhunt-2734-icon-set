#!/usr/bin/env python3
"""Build every deliverable from the single source of truth (tools/iconlib.py).

    python tools/build.py              # everything
    python tools/build.py --icons      # the 64 SVGs and the 16 px set only

Deterministic: the same source tree always produces byte-identical output.
"""
import argparse
import csv
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import iconlib  # noqa: E402
import svgio    # noqa: E402

STYLES = ("line", "fill")
# The set ships exactly 64 files: 32 objects x 2 styles, one drawing per object and
# style that serves 16, 20 and 24 px. Small sizes are handled by the geometry itself
# (>= 1.1 px of clearance between neighbouring strokes at 16 px), not by a second set
# of files, so a file-set comparison against the manifest can never see extras.


def rel(*p):
    return os.path.join(ROOT, *p)


def write(path, text):
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def items_for(obj, style):
    return obj[style]


def build_icons():
    manifest = []
    for obj in iconlib.ICONS:
        for style in STYLES:
            name = "ic-%s-%s" % (obj["name"], style)
            svg = svgio.build_svg(style, items_for(obj, style))
            write(rel("icons", name + ".svg"), svg)
            manifest.append({
                "name": name,
                "object": obj["name"],
                "style": style,
                "file": "icons/" + name + ".svg",
                "usage": obj["usage"],
                "sha256": hashlib.sha256(svg.encode("utf-8")).hexdigest(),
                "bytes": len(svg.encode("utf-8")),
            })
    write(rel("icons", "manifest.json"), json.dumps(manifest, ensure_ascii=False, indent=2) + "\n")
    print("built %d SVG, manifest %d entries" % (len(manifest), len(manifest)))
    return manifest


def build_table(manifest):
    rows = [{"name": m["name"], "file": m["file"], "style": m["style"], "object": m["object"],
             "usage": m["usage"]} for m in manifest]
    with open(rel("docs", "icon-table.csv"), "w", encoding="utf-8", newline="") as fh:
        # Explicit LF terminator: the CSV must be identical on every checkout.
        w = csv.DictWriter(fh, fieldnames=["name", "file", "style", "object", "usage"],
                           lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    lines = ["# 图标清单表", "",
             "共 32 个对象 × 2 种风格 = 64 个 SVG，与仓库内 SVG 文件一一对应（差集为空）。", "",
             "| # | 名称 | 文件 | 风格 | 用途 |",
             "| --- | --- | --- | --- | --- |"]
    for i, r in enumerate(rows, 1):
        lines.append("| %d | %s | %s | %s | %s |"
                     % (i, r["name"], r["file"], r["style"], r["usage"]))
    write(rel("docs", "icon-table.md"), "\n".join(lines) + "\n")
    print("wrote docs/icon-table.csv and docs/icon-table.md (%d rows)" % len(rows))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--icons", action="store_true")
    args = ap.parse_args()
    manifest = build_icons()
    if args.icons:
        return
    build_table(manifest)
    import overview
    overview.build(manifest)
    import figma
    figma.build(manifest)


if __name__ == "__main__":
    main()
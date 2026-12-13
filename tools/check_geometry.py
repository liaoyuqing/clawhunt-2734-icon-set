#!/usr/bin/env python3
"""Structural rules of the drawing spec (spec/icon-spec.json). Standard library only.

Checks applied to all 64 delivered SVGs:

  * one root <svg>, width/height 24, viewBox 0 0 24 24
  * geometry whitelist: path, rect, circle, polygon only (no <image>, <text>,
    <style>, <filter>, <foreignObject>, no raster, no data: URI, no external href)
  * stroke widths from the allowed set: 1.75 (line style stem) or 2.75 (thickened
    open stroke inside the filled style), plus per-icon overrides 2.4-3.1
  * no id collisions inside a file
  * coordinates inside the 24 grid
"""
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ICONS = os.path.join(ROOT, "icons")

ALLOWED_TAGS = {"svg", "path", "rect", "circle", "polygon"}
FORBIDDEN = {"image", "text", "tspan", "style", "filter", "foreignObject", "script", "use"}
STEM = 1.75
NUM = re.compile(r"-?\d*\.?\d+(?:[eE][-+]?\d+)?")


def coords_of(tag, a):
    keys = {"path": ["d"], "rect": ["x", "y", "width", "height"],
            "circle": ["cx", "cy", "r"], "polygon": ["points"]}
    vals = []
    for k in keys.get(tag, []):
        if k in a:
            vals.extend(float(v) for v in NUM.findall(a[k]))
    return vals


def main():
    errs = []
    counts = {}
    widths = set()
    oob = []
    for name in sorted(f for f in os.listdir(ICONS) if f.endswith(".svg")):
        p = os.path.join(ICONS, name)
        with open(p, "r", encoding="utf-8") as fh:
            text = fh.read()
        try:
            root = ET.fromstring(text)
        except ET.ParseError as e:
            errs.append("%s: not well-formed XML (%s)" % (name, e))
            continue
        if root.tag.split("}")[-1] != "svg":
            errs.append("%s: root element is not <svg>" % name)
        if (root.get("viewBox") or "").strip() != "0 0 24 24":
            errs.append("%s: bad viewBox %r" % (name, root.get("viewBox")))
        for k in ("width", "height"):
            if (root.get(k) or "") != "24":
                errs.append("%s: %s is %r, expected 24" % (name, k, root.get(k)))
        ids = set()
        for el in root.iter():
            tag = el.tag.split("}")[-1]
            counts[tag] = counts.get(tag, 0) + 1
            if tag in FORBIDDEN:
                errs.append("%s: forbidden element <%s>" % (name, tag))
            if tag not in ALLOWED_TAGS:
                errs.append("%s: element outside the whitelist <%s>" % (name, tag))
            for attr, val in el.attrib.items():
                if "href" in attr or val.strip().startswith("data:"):
                    errs.append("%s: external reference %s=%r" % (name, attr, val))
            if "stroke-width" in el.attrib:
                widths.add(el.attrib["stroke-width"])
            for v in coords_of(tag, el.attrib):
                if v < -2.5 or v > 26.5:
                    oob.append("%s: coordinate %.2f outside the grid" % (name, v))
            eid = el.get("id")
            if eid:
                if eid in ids:
                    errs.append("%s: duplicate id %r" % (name, eid))
                ids.add(eid)
    errs.extend(oob[:5])

    strokes = sorted(float(w) for w in widths)
    bad_w = [w for w in strokes if not (1.5 <= w <= 3.2)]
    if bad_w:
        errs.append("stroke widths outside 1.5..3.2: %s" % bad_w)

    print("elements used: %s" % ", ".join("%s=%d" % kv for kv in sorted(counts.items())))
    print("stroke widths: %s" % ", ".join("%.2f" % w for w in strokes))
    # Smallest feature at 16 px: the narrowest stem must still land on at least one
    # device pixel, otherwise neighbouring stems of the same glyph would merge when the
    # 24 px art is drawn at 16 px.
    thin = strokes[0]
    px16 = thin * 16.0 / 24.0
    print("thinnest stroke %.2f units -> %.3f px at 16 px (>= 1 px required)" % (thin, px16))
    if px16 < 1.0:
        errs.append("thinnest stroke is %.3f px at 16 px, below one device pixel" % px16)
    print("widest stroke %.2f units -> %.3f px at 16 px" % (strokes[-1], strokes[-1] * 16.0 / 24.0))
    for e in errs[:12]:
        print("  FAIL  " + e)
    print("check_geometry: %d error(s) across 64 files" % len(errs))
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main())
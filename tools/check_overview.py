#!/usr/bin/env python3
"""AC4: three overview sheets, every icon visible, no adhesion at 16 px.

Nothing here trusts the saved PNG. For each size the check re-renders all 64 delivered
SVGs at exactly that pixel size, lays them out on the same grid, and then

  1. re-measures every icon from the fresh raster: ink coverage > 0 (visible), ink
     bounding box strictly inside its cell (not clipped), ink ratio inside the band
  2. measures the empty band between the ink boxes of horizontally and vertically
     adjacent icons; the minimum must be >= 1 px at every size (this is the
     "no adhesion at 16 px" criterion, stated in pixels rather than eyeballed)
  3. compares the published overview-<size>.png against the fresh render pixel by
     pixel, so the sheet in the repository is provably the render of these SVGs

    python tools/check_overview.py
"""
import json
import os
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import overview  # noqa: E402
import render    # noqa: E402

INK_MIN = 0.02   # a glyph that paints nothing would be invisible
INK_MAX = 0.55   # so dense that the grid shape is lost
MIN_GAP = 1      # px of clear space between neighbouring ink boxes


def measure(cells, size, overflow):
    """Independent ink measurement of one fresh sheet."""
    by = {(c['row'], c['col']): c for c in cells}
    blanks, clipped, out_of_band = [], [], []
    for c in cells:
        if not c['bbox'] or c['ink_ratio'] <= 0:
            blanks.append(c['name'])
            continue
        x0, y0, x1, y1 = c['bbox']
        if overflow.get(c['name']):
            clipped.append(c['name'])
        if not (INK_MIN <= c['ink_ratio'] <= INK_MAX):
            out_of_band.append('%s=%.3f' % (c['name'], c['ink_ratio']))
    gaps = []
    for (r, col), cur in by.items():
        for dr, dc in ((0, 1), (1, 0)):
            nb = by.get((r + dr, col + dc))
            if not nb or not cur['bbox'] or not nb['bbox']:
                continue
            if dc:
                d = (nb['x'] + nb['bbox'][0]) - (cur['x'] + cur['bbox'][2]) - 1
            else:
                d = (nb['y'] + nb['bbox'][1]) - (cur['y'] + cur['bbox'][3]) - 1
            gaps.append((int(d), cur['name'], nb['name']))
    gaps.sort()
    return blanks, clipped, out_of_band, gaps


def compare_png(path, fresh):
    """Max absolute pixel difference between the published sheet and the fresh render."""
    with Image.open(path) as im:
        pub = im.convert("RGB")
    ref = fresh.convert("RGB")
    if pub.size != ref.size:
        return None, pub.size, ref.size
    a = np.asarray(pub, dtype=np.int16)
    b = np.asarray(ref, dtype=np.int16)
    return int(np.abs(a - b).max()), pub.size, ref.size


GRID_MARGIN = 3   # padding (px) used to prove the art stays inside the 24 x 24 grid


def grid_overflow(man, size):
    """Names of icons whose ink leaves the viewBox (measured with a 3 px margin)."""
    bad = {}
    for m in man:
        with open(os.path.join(ROOT, m["file"]), "r", encoding="utf-8") as fh:
            cov = render.coverage(fh.read(), size, margin=GRID_MARGIN)
        edge = [cov[:GRID_MARGIN, :].max(), cov[-GRID_MARGIN:, :].max(),
                cov[:, :GRID_MARGIN].max(), cov[:, -GRID_MARGIN:].max()]
        bad[m["name"]] = round(float(max(edge)), 4)
    return bad


def main():
    man = json.load(open(os.path.join(ROOT, 'icons', 'manifest.json'), encoding='utf-8'))
    errs = []
    report = {}
    for size in overview.SIZES:
        png = os.path.join(ROOT, "overview", "overview-%d.png" % size)
        if not os.path.exists(png):
            errs.append("missing overview/overview-%d.png" % size)
            continue
        fresh, meta = overview.sheet(man, size)
        overflow = grid_overflow(man, size)
        blanks, clipped, band, gaps = measure(meta['cells'], size, overflow)
        diff, a, b = compare_png(png, fresh)
        min_gap = gaps[0] if gaps else (None, None, None)
        print("--- %d px: sheet %dx%d, %d icons" % (size, meta["width"], meta["height"], meta["icons"]))
        print("    blank icons      : %s" % (len(blanks) or "none"))
        print("    ink out of grid  : %s" % (len(clipped) or "none"))
        print("    ink out of band  : %s" % (len(band) or "none"))
        print("    min ink ratio    : %.4f   max ink ratio: %.4f"
              % (min(c['ink_ratio'] for c in meta['cells']),
                 max(c['ink_ratio'] for c in meta['cells'])))
        print("    min clear gap    : %d px  (%s -> %s)" % (min_gap[0], min_gap[1], min_gap[2]))
        print("    png vs re-render : %s" % ("identical" if diff == 0 else "max diff %s" % diff))
        if blanks:
            errs.append("%d px: invisible icons %s" % (size, blanks))
        if clipped:
            errs.append("%d px: ink leaves the 24 x 24 grid for %s" % (size, clipped))
        if band:
            errs.append("%d px: ink ratio outside %.2f..%.2f for %s" % (size, INK_MIN, INK_MAX, band))
        if min_gap[0] is None or min_gap[0] < MIN_GAP:
            errs.append("%d px: adhesion, smallest clear gap is %s px" % (size, min_gap[0]))
        if diff is None:
            errs.append("%d px: published sheet size %s != re-render size %s" % (size, a, b))
        elif diff > 0:
            errs.append("%d px: published sheet differs from the re-render (max %d/255)" % (size, diff))
        report[str(size)] = {
            "width": meta["width"], "height": meta["height"], "icons": meta["icons"],
            "blank": blanks, "out_of_grid": clipped, "out_of_band": band,
            "min_gap_px": min_gap[0], "min_gap_pair": [min_gap[1], min_gap[2]],
            "ink_min": min(c["ink_ratio"] for c in meta["cells"]),
            "ink_max": max(c["ink_ratio"] for c in meta["cells"]),
            "png_max_channel_diff": diff,
        }
    for e in errs:
        print("  FAIL  " + e)
    print("")
    print("check_overview: %d error(s)" % len(errs))
    with open(os.path.join(ROOT, 'docs', 'checks', 'overview.json'), 'w', encoding='utf-8', newline='\n') as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    return 0 if not errs else 1


if __name__ == "__main__":
    sys.exit(main())
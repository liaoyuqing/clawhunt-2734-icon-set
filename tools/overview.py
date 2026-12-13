#!/usr/bin/env python3
"""Overview sheets and the adhesion measurements.

Three sheets are produced at their native size (1:1, no scaling anywhere in the
pipeline): every cell holds one delivered SVG rasterized at exactly the sheet size,
so a 16 px sheet really shows 16 px icons. Sheets are laid out as 4 objects x 2 styles
per row, 8 rows, which keeps the line and the filled twin of an object adjacent.

The same rasterization feeds the adhesion check: for each sheet we record the ink
bounding box of every icon, the empty gap between horizontally and vertically adjacent
ink boxes, and the per-icon ink ratio.
"""
import json
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import render  # noqa: E402

SIZES = (16, 20, 24)
COLS = 8          # 4 objects x 2 styles
MARGIN = 8        # sheet border
GAP = None        # resolved per size below
TITLE = 12        # small caption band above the grid
GRID_PAD = 2      # collar used to prove the art stays inside the 24 x 24 grid


def gap(size):
    """Clear band between neighbouring icon cells."""
    return max(6, int(round(size * 0.55)))


def _bbox(cov, thr=0.06):
    rows = (cov > thr).sum(axis=1)
    cols = (cov > thr).sum(axis=0)
    ys = [i for i, v in enumerate(rows) if v]
    xs = [i for i, v in enumerate(cols) if v]
    if not ys or not xs:
        return None
    return xs[0], ys[0], xs[-1], ys[-1]


def sheet(manifest, size):
    """Render the 8 x 8 sheet for one size; return (image, metrics)."""
    g = gap(size)
    cell = size + g
    rows = (len(manifest) + COLS - 1) // COLS
    W = 2 * MARGIN + COLS * cell - g
    H = 2 * MARGIN + TITLE + rows * cell - g
    img = Image.new("RGBA", (W, H), (255, 255, 255, 255))
    dr = ImageDraw.Draw(img)
    font = render.load_font(9)
    note = "clawhunt-2734 icon set - 64 icons at %d px, 1:1" % size
    dr.text((MARGIN, MARGIN - 1), note, fill=(90, 98, 112), font=font)
    cells = []
    for i, m in enumerate(manifest):
        rel_path = m["file"]
        path = os.path.join(ROOT, rel_path)
        with open(path, "r", encoding="utf-8") as fh:
            svg = fh.read()
        cov = render.coverage(svg, size)
        # Ink outside the 24 x 24 grid: rasterize with a 2 px collar and look for ink there.
        pad = render.coverage(svg, size, margin=GRID_PAD)
        collar = max(pad[:GRID_PAD, :].max(), pad[-GRID_PAD:, :].max(),
                     pad[:, :GRID_PAD].max(), pad[:, -GRID_PAD:].max())
        x = MARGIN + (i % COLS) * cell
        y = MARGIN + TITLE + (i // COLS) * cell
        img.alpha_composite(render.to_rgba(cov, bg=(255, 255, 255)), (x, y))
        bb = _bbox(cov)
        cells.append({
            "name": m["name"],
            "source": rel_path,
            "style": m["style"],
            "object": m["object"],
            "col": i % COLS,
            "row": i // COLS,
            "x": x, "y": y,
            "ink_ratio": round(float(cov.mean()), 6),
            "bbox": list(bb) if bb else None,
            "out_of_grid": bool(collar > 0.02),
        })
    return img, {"size": size, "gap": g, "cell": cell, "width": W, "height": H,
                 "icons": len(cells), "cells": cells}


def _gaps(cells, size, g):
    """Minimum empty band between the ink boxes of adjacent icons."""
    by = {(c["row"], c["col"]): c for c in cells}
    gaps = []
    for (r, c), cur in by.items():
        for dr, dc in ((0, 1), (1, 0)):
            nb = by.get((r + dr, c + dc))
            if not nb or not cur["bbox"] or not nb["bbox"]:
                continue
            if dc:
                d = (nb["x"] + nb["bbox"][0]) - (cur["x"] + cur["bbox"][2]) - 1
            else:
                d = (nb["y"] + nb["bbox"][1]) - (cur["y"] + cur["bbox"][3]) - 1
            gaps.append({"a": cur["name"], "b": nb["name"], "px": int(d)})
    gaps.sort(key=lambda x: x["px"])
    return gaps


def magnified(src, factor, dst):
    """Nearest-neighbour enlargement: inspection aid only, never a measurement input."""
    with Image.open(src) as im:
        im.convert("RGB").resize((im.width * factor, im.height * factor), Image.NEAREST).save(dst)


def build(manifest):
    metrics = {"sizes": [], "generated_by": "tools/overview.py", "sheets": []}
    for size in SIZES:
        img, meta = sheet(manifest, size)
        out = os.path.join(ROOT, "overview", "overview-%d.png" % size)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        img.convert("RGB").save(out)
        g = meta["gap"]
        gaps = _gaps(meta["cells"], size, g)
        meta["min_gap_px"] = gaps[0]["px"] if gaps else None
        meta["min_gap_pair"] = gaps[0] if gaps else None
        meta["edge_overflow"] = [c["name"] for c in meta["cells"] if c["out_of_grid"]]
        meta["blank_cells"] = [c["name"] for c in meta["cells"] if not c["bbox"]]
        meta["ink_ratio_min"] = min(c["ink_ratio"] for c in meta["cells"])
        meta["ink_ratio_max"] = max(c["ink_ratio"] for c in meta["cells"])
        metrics["sizes"].append(meta)
        metrics["sheets"].append({"size": size, "file": "overview/overview-%d.png" % size,
                                  "width": meta["width"], "height": meta["height"],
                                  "icons": meta["icons"]})
        print("overview-%d.png %dx%d, %d icons, min gap %d px, ink %.3f..%.3f"
              % (size, meta["width"], meta["height"], meta["icons"], meta["min_gap_px"],
                 meta["ink_ratio_min"], meta["ink_ratio_max"]))
    with open(os.path.join(ROOT, "overview", "overview-metrics.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(metrics, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    magnified(os.path.join(ROOT, "overview", "overview-16.png"), 8,
              os.path.join(ROOT, "overview", "overview-16-magnified-8x.png"))
    build_pdf()
    return metrics


def build_pdf():
    try:
        import reportlab
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.utils import ImageReader
        from reportlab.pdfgen import canvas as rcanvas
        # Fixed document metadata so rebuilds produce the same bytes.
        reportlab.rl_config.invariant = 1
    except Exception:
        print("reportlab missing: overview.pdf skipped")
        return
    out = os.path.join(ROOT, "overview", "overview.pdf")
    c = rcanvas.Canvas(out, pagesize=A4)
    for size in SIZES:
        png = os.path.join(ROOT, "overview", "overview-%d.png" % size)
        if not os.path.exists(png):
            continue
        with Image.open(png) as im:
            w, h = im.size
        pgw, pgh = A4
        scale = min((pgw - 70) / w, (pgh - 120) / h)
        c.setFont("Helvetica", 14)
        c.drawString(35, pgh - 45, "clawhunt-2734 icon set - %d px overview (64 icons)" % size)
        c.setFont("Helvetica", 9)
        c.drawString(35, pgh - 62, "Sheet is %d x %d px at 1:1; printed scaling in this PDF does not change the pixel grid."
                     % (w, h))
        # An ImageReader makes reportlab name the XObject after the image bytes
        # instead of the file path, so the PDF is byte-identical in any checkout.
        c.drawImage(ImageReader(png), 35, 60, w * scale, h * scale, mask=None)
        c.showPage()
    c.save()
    print("wrote overview/overview.pdf")


if __name__ == "__main__":
    import build
    build.main()
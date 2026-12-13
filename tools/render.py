"""Rasterizer for the delivered SVG art (PIL + numpy only, no external SVG engine).

Every SVG shape is flattened to subpaths and painted with an explicit paint model:

  fill    winding fill of one subpath
  eo      evenodd fill of a subpath group (XOR of its subpaths)
  stroke  round-capped stroke of a subpath at width sw

Rasterization happens at 4x the target size and is box-filtered down, which gives the
anti-aliased coverage used for the ink and adhesion measurements. The
'<use href>' + '<mask>' construction of the filled style is replayed exactly:
union of the uncut art and (art minus counters).
"""
import math
import re
import xml.etree.ElementTree as ET

import numpy as np
from PIL import Image, ImageDraw, ImageFont

LETTERBOX = 24  # px padding around every icon inside its overview cell
SS = 4          # supersampling factor

_NUM = re.compile(r"-?\d*\.?\d+(?:[eE][-+]?\d+)?")
_TOK = re.compile(r"[MmLlHhVvAaCcSsQqTtZz]|-?\d*\.?\d+(?:[eE][-+]?\d+)?")


def _arc_pts(x1, y1, rx, ry, phi, large, sweep, x2, y2, steps=64):
    if rx == 0 or ry == 0:
        return [(x2, y2)]
    cp, sp = math.cos(math.radians(phi)), math.sin(math.radians(phi))
    dx2, dy2 = (x1 - x2) / 2.0, (y1 - y2) / 2.0
    x1p = cp * dx2 + sp * dy2
    y1p = -sp * dx2 + cp * dy2
    rx, ry = abs(rx), abs(ry)
    lam = (x1p ** 2) / (rx ** 2) + (y1p ** 2) / (ry ** 2)
    if lam > 1:
        s = math.sqrt(lam)
        rx, ry = rx * s, ry * s
    sign = -1.0 if large == sweep else 1.0
    num = rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    co = sign * math.sqrt(max(0.0, num / den)) if den else 0.0
    cxp = co * rx * y1p / ry
    cyp = -co * ry * x1p / rx
    cx = cp * cxp - sp * cyp + (x1 + x2) / 2.0
    cy = sp * cxp + cp * cyp + (y1 + y2) / 2.0

    def ang(ux, uy, vx, vy):
        d = (ux * vx + uy * vy) / (math.hypot(ux, uy) * math.hypot(vx, vy))
        a = math.acos(max(-1.0, min(1.0, d)))
        return -a if (ux * vy - uy * vx) < 0 else a

    th1 = ang(1, 0, (x1p - cxp) / rx, (y1p - cyp) / ry)
    dth = ang((x1p - cxp) / rx, (y1p - cyp) / ry, (-x1p - cxp) / rx, (-y1p - cyp) / ry)
    if not sweep and dth > 0:
        dth -= 2 * math.pi
    elif sweep and dth < 0:
        dth += 2 * math.pi
    out = []
    for k in range(1, steps + 1):
        th = th1 + dth * k / float(steps)
        out.append((cx + rx * math.cos(th) * cp - ry * math.sin(th) * sp,
                    cy + rx * math.cos(th) * sp + ry * math.sin(th) * cp))
    return out


def flatten_path(d):
    """Return [(points, closed), ...] subpaths of one SVG path."""
    tok = _TOK.findall(d)
    i = 0
    cur = (0.0, 0.0)
    start = (0.0, 0.0)
    subs = []
    pts = []
    closed = False
    cmd = None
    last_c = None

    def flush():
        nonlocal pts, closed
        if len(pts) >= 2:
            subs.append((list(pts), closed))
        pts = []
        closed = False

    def num():
        nonlocal i
        if i >= len(tok):
            raise ValueError("path data ended early: %r" % d)
        v = float(tok[i])
        i += 1
        return v

    while i < len(tok):
        t = tok[i]
        if t in "MmLlHhVvAaCcSsQqTtZz":
            cmd = t
            i += 1
        elif cmd is None:
            raise ValueError("path does not start with a command: %r" % d)
        if cmd in "Zz":
            closed = True
            if pts:
                pts.append(start)
            cur = start
            last_c = None
            continue
        if cmd in "Mm":
            if pts:
                flush()
            x, y = num(), num()
            if cmd == "m":
                x, y = cur[0] + x, cur[1] + y
            cur = (x, y)
            start = cur
            pts = [cur]
            last_c = None
            cmd = "L" if cmd == "M" else "l"
        elif cmd in "Ll":
            x, y = num(), num()
            if cmd == "l":
                x, y = cur[0] + x, cur[1] + y
            cur = (x, y)
            pts.append(cur)
            last_c = None
        elif cmd in "Hh":
            v = num()
            cur = (v, cur[1]) if cmd == "H" else (cur[0] + v, cur[1])
            pts.append(cur)
            last_c = None
        elif cmd in "Vv":
            v = num()
            cur = (cur[0], v) if cmd == "V" else (cur[0], cur[1] + v)
            pts.append(cur)
            last_c = None
        elif cmd in "Aa":
            rx, ry, phi, large, sweep = num(), num(), num(), num(), num()
            x, y = num(), num()
            if cmd == "a":
                x, y = cur[0] + x, cur[1] + y
            pts.extend(_arc_pts(cur[0], cur[1], rx, ry, phi, int(large), int(sweep), x, y))
            cur = (x, y)
            last_c = None
        elif cmd in "Cc":
            x0, y0 = cur
            v = [num() for _ in range(6)]
            if cmd == "c":
                v = [x0 + v[0], y0 + v[1], x0 + v[2], y0 + v[3], x0 + v[4], y0 + v[5]]
            last_c = (v[2], v[3])
            for k in range(1, 33):
                s = k / 32.0
                m = 1 - s
                pts.append((m ** 3 * x0 + 3 * m * m * s * v[0] + 3 * m * s * s * v[2] + s ** 3 * v[4],
                            m ** 3 * y0 + 3 * m * m * s * v[1] + 3 * m * s * s * v[3] + s ** 3 * v[5]))
            cur = (v[4], v[5])
        elif cmd in "Ss":
            x0, y0 = cur
            w = [num() for _ in range(4)]
            if cmd == "s":
                w = [x0 + w[0], y0 + w[1], x0 + w[2], y0 + w[3]]
            c1 = (2 * x0 - last_c[0], 2 * y0 - last_c[1]) if last_c else (x0, y0)
            v = [c1[0], c1[1], w[0], w[1], w[2], w[3]]
            last_c = (w[0], w[1])
            for k in range(1, 33):
                s = k / 32.0
                m = 1 - s
                pts.append((m ** 3 * x0 + 3 * m * m * s * v[0] + 3 * m * s * s * v[2] + s ** 3 * v[4],
                            m ** 3 * y0 + 3 * m * m * s * v[1] + 3 * m * s * s * v[3] + s ** 3 * v[5]))
            cur = (v[4], v[5])
        elif cmd in "QqTt":
            x0, y0 = cur
            if cmd in "Qq":
                w = [num() for _ in range(4)]
                if cmd == "q":
                    w = [x0 + w[0], y0 + w[1], x0 + w[2], y0 + w[3]]
                cx, cy, ex, ey = w
            else:
                w = [num() for _ in range(2)]
                ex, ey = (x0 + w[0], y0 + w[1]) if cmd == "t" else (w[0], w[1])
                cx, cy = (2 * x0 - last_c[0], 2 * y0 - last_c[1]) if last_c else (x0, y0)
            last_c = (cx, cy)
            for k in range(1, 25):
                s = k / 24.0
                m = 1 - s
                pts.append((m * m * x0 + 2 * m * s * cx + s * s * ex,
                            m * m * y0 + 2 * m * s * cy + s * s * ey))
            cur = (ex, ey)
        else:
            raise ValueError("unsupported path command %r in %r" % (cmd, d))
    flush()
    return subs


def _rrect(x, y, w, h, rx, steps=10):
    rx = max(0.0, min(rx or 0.0, w / 2.0, h / 2.0))
    if rx <= 0.001:
        return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]
    pts = []
    for (cx, cy), a1, a2 in (((x + w - rx, y + rx), -90, 0), ((x + w - rx, y + h - rx), 0, 90),
                             ((x + rx, y + h - rx), 90, 180), ((x + rx, y + rx), 180, 270)):
        for k in range(steps + 1):
            a = math.radians(a1 + (a2 - a1) * k / float(steps))
            pts.append((cx + rx * math.cos(a), cy + rx * math.sin(a)))
    return pts


def _ellipse(cx, cy, rx, ry, steps=128):
    return [(cx + rx * math.cos(2 * math.pi * k / steps), cy + ry * math.sin(2 * math.pi * k / steps))
            for k in range(steps)]


def prims_of(el, gid):
    """Shapes of one element as [dict(pts, closed, mode, sw, group)]."""
    tag = el.tag.split("}")[-1]
    a = el.attrib
    out = []
    fill = (a.get("fill") or "").lower()
    stroke = (a.get("stroke") or "").lower()
    sw = float(a.get("stroke-width", 0) or 0)
    if tag == "path":
        subs = flatten_path(a.get("d", ""))
        if fill in ("currentcolor", "#000", "black"):
            eo = (a.get("fill-rule") or "") == "evenodd"
            for pts, cl in subs:
                out.append({"pts": pts, "closed": True, "mode": "eo" if eo else "fill",
                            "sw": 0.0, "group": gid})
        if sw > 0 and stroke in ("currentcolor", "#000", "black"):
            for pts, cl in subs:
                out.append({"pts": pts, "closed": cl, "mode": "stroke", "sw": sw, "group": gid})
    elif tag == "polygon":
        nums = [float(v) for v in _NUM.findall(a.get("points", ""))]
        out.append({"pts": list(zip(nums[0::2], nums[1::2])), "closed": True,
                    "mode": "fill", "sw": 0.0, "group": gid})
    elif tag == "circle":
        cx, cy, r = float(a["cx"]), float(a["cy"]), float(a["r"])
        pts = _ellipse(cx, cy, r, r)
        if sw > 0 and stroke in ("currentcolor", "#000", "black"):
            out.append({"pts": pts, "closed": True, "mode": "stroke", "sw": sw, "group": gid})
        else:
            out.append({"pts": pts, "closed": True, "mode": "fill", "sw": 0.0, "group": gid})
    elif tag == "rect":
        pts = _rrect(float(a["x"]), float(a["y"]), float(a["width"]), float(a["height"]),
                     float(a.get("rx", 0) or 0))
        if sw > 0 and stroke in ("currentcolor", "#000", "black"):
            out.append({"pts": pts, "closed": True, "mode": "stroke", "sw": sw, "group": gid})
        else:
            out.append({"pts": pts, "closed": True, "mode": "fill", "sw": 0.0, "group": gid})
    return out


def parse_svg(svg_text):
    root = ET.fromstring(svg_text)
    defs, masks = {}, {}
    gid = [0]

    def nid():
        gid[0] += 1
        return gid[0]

    for el in root:
        if el.tag.split("}")[-1] != "defs":
            continue
        for ch in el:
            ct = ch.tag.split("}")[-1]
            if ct == "g" and ch.get("id"):
                defs[ch.get("id")] = list(ch)
            elif ct == "mask" and ch.get("id"):
                masks[ch.get("id")] = [c for c in ch
                                       if (c.get("fill") or "").lower() in ("#000", "black")
                                       or (c.get("stroke") or "").lower() in ("#000", "black")]
    plain, masked = [], []
    for el in root:
        t = el.tag.split("}")[-1]
        if t == "use":
            ref = (el.get("href") or el.get("{http://www.w3.org/1999/xlink}href") or "").lstrip("#")
            body = []
            for ch in defs.get(ref, []):
                body.extend(prims_of(ch, nid()))
            if el.get("mask"):
                mid = (el.get("mask") or "").replace("url(#", "").replace(")", "")
                holes = []
                for ch in masks.get(mid, []):
                    holes.extend(prims_of(ch, nid()))
                masked.append((body, holes))
            else:
                plain.extend(body)
        elif t in ("path", "polygon", "circle", "rect"):
            plain.extend(prims_of(el, nid()))
    return plain, masked


def _paint(prims, W, scale, off=0.0):
    """Coverage array in [0,1]. evenodd groups use a crossing count (odd = filled)."""
    base = Image.new("L", (W, W), 0)
    dr = ImageDraw.Draw(base)
    counts = {}

    def tp(p):
        return (p[0] * scale + off, p[1] * scale + off)

    for pr in prims:
        sp = [tp(p) for p in pr["pts"]]
        if pr.get("closed") and len(sp) > 2 and pr["mode"] == "stroke":
            # A closed subpath has a closing segment; without it the joining edge of a
            # rounded rectangle would simply disappear.
            sp = sp + [sp[0]]
        mode = pr["mode"]
        if mode == "fill":
            dr.polygon(sp, fill=255)
        elif mode == "eo":
            cnt = counts.get(pr["group"])
            if cnt is None:
                cnt = np.zeros((W, W), dtype=np.int16)
                counts[pr["group"]] = cnt
            tmp = Image.new("L", (W, W), 0)
            ImageDraw.Draw(tmp).polygon(sp, fill=1)
            cnt += np.asarray(tmp, dtype=np.int16)
        elif mode == "stroke":
            r = pr["sw"] / 2.0 * scale
            for k in range(len(sp) - 1):
                x1, y1 = sp[k]
                x2, y2 = sp[k + 1]
                L = math.hypot(x2 - x1, y2 - y1)
                if L > 0.01:
                    nx, ny = -(y2 - y1) / L * r, (x2 - x1) / L * r
                    dr.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                                (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], fill=255)
                for cx, cy in ((x1, y1), (x2, y2)):
                    dr.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    acc = np.asarray(base).astype(np.float32) / 255.0
    for cnt in counts.values():
        acc = np.maximum(acc, (cnt % 2).astype(np.float32))
    return acc


def coverage(svg_text, size_px, ss=SS, margin=0):
    """Coverage in [0,1] of one SVG rasterized at size_px.

    margin > 0 pads the canvas by that many output pixels on every side, which lets a
    caller prove that no ink leaves the 24 x 24 grid instead of guessing from an edge
    pixel count. The painted area still maps the viewBox 1:1 onto size_px.
    """
    plain, masked = parse_svg(svg_text)
    scale = (size_px / 24.0) * ss
    out_px = size_px + 2 * margin
    W = int(round(out_px * ss))
    off = margin * ss
    acc = np.zeros((W, W), dtype=np.float32)

    def paint(prims):
        layer = _paint(prims, W, scale, off)
        return layer

    if plain:
        acc = np.maximum(acc, paint(plain))
    for body, holes in masked:
        keep = paint(body)
        cut = paint(holes)
        acc = np.maximum(acc, keep * (1.0 - cut))
    img = Image.fromarray((np.clip(acc, 0, 1) * 255).round().astype(np.uint8), "L")
    return np.asarray(img.resize((out_px, out_px), Image.BOX)).astype(np.float32) / 255.0


def to_rgba(cov, fg=(23, 30, 45), bg=None):
    h, w = cov.shape
    out = np.zeros((h, w, 4), dtype=np.float32)
    for k in range(3):
        out[..., k] = fg[k] / 255.0
        if bg is not None:
            out[..., k] = out[..., k] * cov + (bg[k] / 255.0) * (1 - cov)
    out[..., 3] = 1.0 if bg is not None else cov
    return Image.fromarray((np.clip(out, 0, 1) * 255).round().astype(np.uint8), "RGBA")


def cell(size_px, cov, fg=(23, 30, 45), bg=(255, 255, 255), pad=LETTERBOX):
    W = int(round(size_px)) + 2 * pad
    canvas = Image.new("RGBA", (W, W), bg + (255,))
    canvas.alpha_composite(to_rgba(cov, fg=fg, bg=bg), (pad, pad))
    return canvas


def load_font(size, bold=False):
    names = ("seguisb.ttf", "arialbd.ttf") if bold else ("segoeui.ttf", "arial.ttf")
    for name in names + ("DejaVuSans.ttf",):
        try:
            return ImageFont.truetype(name, size)
        except Exception:
            continue
    return ImageFont.load_default()
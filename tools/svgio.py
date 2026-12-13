"""SVG writer for the icon set.

One geometry vocabulary serves both styles (see tools/iconlib.py):

  poly   closed polygon (close=False -> open polyline, always stroked)
  circle round shape, stroked in the line style
  rect   rounded rectangle, stroked in the line style
  nline  straight stroke
  arc    circular-arc stroke
  ring   donut
  gear   toothed ring
  wedge  pie slice
  annulus ring sector
  frame  rectangular band of thickness t
  dot    solid dot in both styles
  holes  counters cut out of the shapes painted before it (filled style only)

Line style strokes every shape at sw (default 1.75) with round caps and joins.

Fill style paints closed shapes, thickens open strokes, and cuts counters by appending
the counter outlines to the same <path> under fill-rule="evenodd", so a filled icon is
derived from the same coordinates as its line twin and the delivered files contain no
mask, no <defs>, and no paint value other than currentColor.
"""
import math

S = 1.75   # line stroke width on the 24 grid
FS = 2.75  # thickened stroke used by the filled style


def fmt(v):
    s = ("%.2f" % float(v)).rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _a(**kw):
    return " ".join('%s="%s"' % (k.replace("_", "-"), v) for k, v in kw.items() if v is not None)


def _rrect_pts(x, y, w, h, rx, steps=8):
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


def _arc_d(cx, cy, r, a1, a2, to_center=False):
    x1 = cx + r * math.cos(math.radians(a1))
    y1 = cy + r * math.sin(math.radians(a1))
    x2 = cx + r * math.cos(math.radians(a2))
    y2 = cy + r * math.sin(math.radians(a2))
    large = 1 if abs(a2 - a1) % 360 > 180 else 0
    sweep = 1 if a2 > a1 else 0
    if to_center:
        return "M%s %s L%s %s A%s %s 0 %d %d %s %s Z" % (
            fmt(cx), fmt(cy), fmt(x1), fmt(y1), fmt(r), fmt(r), large, sweep, fmt(x2), fmt(y2))
    return "M%s %s A%s %s 0 %d %d %s %s" % (fmt(x1), fmt(y1), fmt(r), fmt(r), large, sweep,
                                             fmt(x2), fmt(y2))


def _poly_d(pts, close=True):
    if not pts:
        return ""
    body = "M%s %s" % (fmt(pts[0][0]), fmt(pts[0][1]))
    body += " " + " ".join("L%s %s" % (fmt(x), fmt(y)) for x, y in pts[1:])
    return body + " Z" if close else body


def _ell_d(cx, cy, r):
    return "M%s %s A%s %s 0 1 0 %s %s A%s %s 0 1 0 %s %s Z" % (
        fmt(cx - r), fmt(cy), fmt(r), fmt(r), fmt(cx + r), fmt(cy),
        fmt(r), fmt(r), fmt(cx - r), fmt(cy))


def _gear_pts(cx, cy, ro, rr, teeth, tfrac):
    pts = []
    step = 360.0 / teeth
    for k in range(teeth):
        base = k * step
        for frac, rad in ((0.0, rr), (tfrac * 0.55, ro), (tfrac * 1.45, ro), (tfrac * 2.0, rr)):
            a = math.radians(base + frac * step)
            pts.append((cx + rad * math.cos(a), cy + rad * math.sin(a)))
    return pts


def _band_pts(cx, cy, r, a1, a2, w, steps=40):
    """Closed outline of a stroked arc at width w: the counter outline of an arc hole."""
    outer, inner = r + w / 2.0, r - w / 2.0
    pts = []
    for k in range(steps + 1):
        a = math.radians(a1 + (a2 - a1) * k / float(steps))
        pts.append((cx + outer * math.cos(a), cy + outer * math.sin(a)))
    for k in range(steps + 1):
        a = math.radians(a2 + (a1 - a2) * k / float(steps))
        pts.append((cx + inner * math.cos(a), cy + inner * math.sin(a)))
    return pts


def _seg_pts(x1, y1, x2, y2, w):
    """Closed outline of a round-capped segment at width w."""
    d = math.hypot(x2 - x1, y2 - y1)
    if d < 0.001:
        return []
    nx, ny = -(y2 - y1) / d * w / 2.0, (x2 - x1) / d * w / 2.0
    return [(x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)]


def strokes(it):
    """True when the item is painted as an open stroke rather than a filled area."""
    k = it["kind"]
    if k in ("nline", "arc"):
        return True
    if k == "poly":
        return not it.get("close", True)
    return False


def subpaths(it):
    """Area outlines of one item as a list of path data strings."""
    k = it["kind"]
    if k == "poly":
        return [] if not it.get("close", True) else [_poly_d(it["pts"])]
    if k == "evenodd":
        return [_poly_d(p) for p in it["polys"]]
    if k in ("circle", "dot"):
        return [_ell_d(it["cx"], it["cy"], it["r"])]
    if k == "rect":
        return [_poly_d(_rrect_pts(it["x"], it["y"], it["w"], it["h"], it.get("rx") or 0.0))]
    if k == "ring":
        ro, ri = it["r"] + it["w"] / 2.0, it["r"] - it["w"] / 2.0
        return [_ell_d(it["cx"], it["cy"], ro), _ell_d(it["cx"], it["cy"], ri)]
    if k == "gear":
        return [_poly_d(_gear_pts(it["cx"], it["cy"], it["r_outer"], it["r_root"],
                                 it["teeth"], it["tooth"]))]
    if k == "wedge":
        return [_arc_d(it["cx"], it["cy"], it["r"], it["a1"], it["a2"], True)]
    if k == "annulus":
        return [_arc_d(it["cx"], it["cy"], it["r_outer"], it["a1"], it["a2"]),
                _arc_d(it["cx"], it["cy"], it["r_inner"], it["a2"], it["a1"])]
    if k == "frame":
        t = it["t"]
        outer = _rrect_pts(it["x"], it["y"], it["w"], it["h"], it.get("rx") or 0.0)
        inner = _rrect_pts(it["x"] + t, it["y"] + t, it["w"] - 2 * t, it["h"] - 2 * t,
                           max(0.0, (it.get("rx") or 0.0) - t))
        return [_poly_d(outer), _poly_d(inner)]
    if k == "arc":
        return [_poly_d(_band_pts(it["cx"], it["cy"], it["r"], it["a1"], it["a2"],
                                  it.get("sw") or FS))]
    if k == "nline":
        pts = _seg_pts(it["x1"], it["y1"], it["x2"], it["y2"], it.get("sw") or FS)
        return [_poly_d(pts)] if pts else []
    raise ValueError("no outline for %r" % k)


def _stroke(it, color="currentColor", width=None):
    k = it["kind"]
    w = fmt(width if width is not None else (it.get("sw") or S))
    cap = 'stroke-linecap="round" stroke-linejoin="round"'
    if k == "poly":
        return '<path d="%s" fill="none" stroke="%s" stroke-width="%s" %s/>' % (
            _poly_d(it["pts"], it.get("close", True)), color, w, cap)
    if k == "circle":
        return '<circle %s fill="none" stroke="%s" stroke-width="%s"/>' % (
            _a(cx=fmt(it["cx"]), cy=fmt(it["cy"]), r=fmt(it["r"])), color, w)
    if k == "rect":
        return '<rect %s fill="none" stroke="%s" stroke-width="%s"/>' % (
            _a(x=fmt(it["x"]), y=fmt(it["y"]), width=fmt(it["w"]), height=fmt(it["h"]),
               rx=fmt(it["rx"]) if it.get("rx") else None), color, w)
    if k == "nline":
        return ('<path d="M%s %s L%s %s" fill="none" stroke="%s" stroke-width="%s" '
                'stroke-linecap="round"/>' % (fmt(it["x1"]), fmt(it["y1"]), fmt(it["x2"]),
                                               fmt(it["y2"]), color, w))
    if k == "arc":
        return ('<path d="%s" fill="none" stroke="%s" stroke-width="%s" stroke-linecap="round"/>'
                % (_arc_d(it["cx"], it["cy"], it["r"], it["a1"], it["a2"]), color, w))
    if k == "gear":
        pts = _gear_pts(it["cx"], it["cy"], it["r_root"], it["r_root"], it["teeth"], it["tooth"])
        return ('<path d="%s" fill="none" stroke="%s" stroke-width="%s" '
                'stroke-linejoin="round"/>' % (_poly_d(pts), color, w))
    raise ValueError("cannot stroke %r" % k)


def _area(ds, color="currentColor"):
    rule = ' fill-rule="evenodd"' if len(ds) > 1 else ""
    return '<path d="%s" fill="%s"%s/>' % (" ".join(ds), color, rule)


def _fill(it, color="currentColor"):
    if strokes(it):
        return _stroke(it, color, it.get("sw") or FS)
    return _area(subpaths(it), color)


def bbox(it):
    """Axis-aligned bounds of one item on the 24 grid (used to decide what a counter cuts)."""
    k = it["kind"]
    if k == "poly":
        xs = [p[0] for p in it["pts"]]
        ys = [p[1] for p in it["pts"]]
        return min(xs), min(ys), max(xs), max(ys)
    if k in ("circle", "dot", "ring"):
        r = it["r"] + (it["w"] / 2.0 if k == "ring" else 0.0)
        return it["cx"] - r, it["cy"] - r, it["cx"] + r, it["cy"] + r
    if k in ("rect", "frame"):
        return it["x"], it["y"], it["x"] + it["w"], it["y"] + it["h"]
    if k in ("gear", "wedge", "annulus"):
        r = it.get("r_outer") or it.get("r") or it.get("r_root")
        return it["cx"] - r, it["cy"] - r, it["cx"] + r, it["cy"] + r
    if k == "nline":
        return (min(it["x1"], it["x2"]), min(it["y1"], it["y2"]),
                max(it["x1"], it["x2"]), max(it["y1"], it["y2"]))
    if k == "arc":
        r = it["r"] + (it.get("sw") or FS) / 2.0
        return it["cx"] - r, it["cy"] - r, it["cx"] + r, it["cy"] + r
    return (0.0, 0.0, 24.0, 24.0)


def _overlaps(a, b, pad=0.0):
    return not (a[2] <= b[0] + pad or b[2] <= a[0] + pad
                or a[3] <= b[1] + pad or b[3] <= a[1] + pad)


class Writer(object):
    def __init__(self):
        self.body = []
        self.pending = []

    def emit(self, items, mode):
        for it in items:
            if it.get("kind") == "holes":
                self.cut(it["holes"])
            elif mode == "line" and it.get("kind") == "dot":
                self.body.append(_area(subpaths(it)))
            elif mode == "line" and it.get("kind") == "ring":
                self.body.append(_area(subpaths(it)))
            elif mode == "line":
                self.body.append(_stroke(it))
            elif strokes(it):
                self.body.append(_stroke(it, "currentColor", it.get("sw") or FS))
            else:
                self.pending.append(it)
        self.flush()

    def cut(self, holes):
        """Punch the counters out of the shapes painted since the last cut.

        A counter only becomes part of a path under fill-rule="evenodd" when it actually
        lies on that shape; a counter next to a shape would otherwise add ink instead of
        removing it, so each shape only receives the counters that intersect it.
        """
        if not self.pending:
            self.flush()
            return
        for it in self.pending:
            mine = []
            bb = bbox(it)
            for h in holes:
                hb = bbox(h)
                if _overlaps(bb, hb, -0.4):
                    hd = subpaths(h)
                    if hd and hb[0] > bb[0] + 0.2 and hb[1] > bb[1] + 0.2                             and hb[2] < bb[2] - 0.2 and hb[3] < bb[3] - 0.2:
                        mine.extend(hd)
                    elif hd:
                        # Straddling counter (e.g. the calendar divider): keep it, the
                        # evenodd rule still erases the covered part of the shape.
                        mine.extend(hd)
            self.body.append(_area(subpaths(it) + mine) if mine else _fill(it))
        self.pending = []

    def flush(self):
        for it in self.pending:
            self.body.append(_fill(it))
        self.pending = []


def build_svg(style, items, standalone=True):
    w = Writer()
    w.emit(items, "line" if style == "line" else "fill")
    body = "".join(w.body)
    if not standalone:
        return body
    head = ('<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24" '
            'fill="none" aria-hidden="true">')
    return head + body + "</svg>\n"
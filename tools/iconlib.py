
"""Icon geometry: 32 objects on a 24 px grid, authored once per style.

Vocabulary (see tools/svgio.py): poly, circle, rect, nline, arc, ring, gear, wedge,
annulus, frame, holes. The line style strokes every shape at S = 1.75 with round caps
and joins; the filled style paints closed shapes solid and cuts counters through an
SVG mask, so a filled icon is derived from the same coordinates as its line twin.
"""
import math

S = 1.75    # line stroke width on the 24 grid
FS = 2.75   # thickened open stroke used by the filled style


# ------------------------------------------------------------------ vocabulary
def poly(pts, close=True):
    return {"kind": "poly", "pts": pts, "close": close}


def circle(cx, cy, r):
    return {"kind": "circle", "cx": cx, "cy": cy, "r": r}


def rect(x, y, w, h, rx=0.0):
    return {"kind": "rect", "x": x, "y": y, "w": w, "h": h, "rx": rx}


def nline(x1, y1, x2, y2, sw=None):
    return {"kind": "nline", "x1": x1, "y1": y1, "x2": x2, "y2": y2, "sw": sw}


def arc(cx, cy, r, a1, a2, sw=None):
    return {"kind": "arc", "cx": cx, "cy": cy, "r": r, "a1": a1, "a2": a2, "sw": sw}


def ring(cx, cy, r, w=None):
    return {"kind": "ring", "cx": cx, "cy": cy, "r": r, "w": w}


def gear(cx, cy, r_outer, r_root, teeth, tooth):
    return {"kind": "gear", "cx": cx, "cy": cy, "r_outer": r_outer, "r_root": r_root,
            "teeth": teeth, "tooth": tooth}


def wedge(cx, cy, r, a1, a2):
    return {"kind": "wedge", "cx": cx, "cy": cy, "r": r, "a1": a1, "a2": a2}


def annulus(cx, cy, r_outer, r_inner, a1, a2):
    return {"kind": "annulus", "cx": cx, "cy": cy, "r_outer": r_outer, "r_inner": r_inner,
            "a1": a1, "a2": a2}


def frame(x, y, w, h, t, rx=0.0):
    """Rectangular band of thickness t (a stroked rectangle, filled)."""
    return {"kind": "frame", "x": x, "y": y, "w": w, "h": h, "t": t, "rx": rx}


def dot(cx, cy, r):
    """A dot is solid in both styles."""
    return {"kind": "dot", "cx": cx, "cy": cy, "r": r}


def holes(*items):
    return {"kind": "holes", "holes": list(items)}


def arcpts(cx, cy, r, a1, a2, n=24):
    return [(cx + r * math.cos(math.radians(a1 + (a2 - a1) * k / float(n))),
             cy + r * math.sin(math.radians(a1 + (a2 - a1) * k / float(n)))) for k in range(n + 1)]


# ------------------------------------------------------------------ transforms
def _tp(p, k):
    return (12 + (p[0] - 12) * k, 12 + (p[1] - 12) * k)




# ------------------------------------------------------------------ transforms
def _tp(p, k):
    return (12 + (p[0] - 12) * k, 12 + (p[1] - 12) * k)


def scaled(items, k=1.0, dw=0.0):
    """Uniform scale about the grid centre plus a stroke delta: the 16 px simplification."""
    out = []
    for src in items:
        it = dict(src)
        kind = it["kind"]
        if kind == "poly":
            it["pts"] = [_tp(p, k) for p in it["pts"]]
        elif kind in ("circle", "ring", "dot"):
            it["cx"], it["cy"] = _tp((it["cx"], it["cy"]), k)
            it["r"] = it["r"] * k
            if it.get("sw") is not None:
                it["sw"] = it["sw"] + dw
        elif kind == "rect":
            it["x"], it["y"] = _tp((it["x"], it["y"]), k)
            it["w"], it["h"] = it["w"] * k, it["h"] * k
            it["rx"] = (it.get("rx") or 0.0) * k
        elif kind == "frame":
            it["x"], it["y"] = _tp((it["x"], it["y"]), k)
            it["w"], it["h"] = it["w"] * k, it["h"] * k
            it["t"] = it["t"] + dw
            it["rx"] = (it.get("rx") or 0.0) * k
        elif kind == "nline":
            it["x1"], it["y1"] = _tp((it["x1"], it["y1"]), k)
            it["x2"], it["y2"] = _tp((it["x2"], it["y2"]), k)
            it["sw"] = (it["sw"] or S) + dw
        elif kind == "arc":
            it["cx"], it["cy"] = _tp((it["cx"], it["cy"]), k)
            it["r"] = it["r"] * k
            it["sw"] = (it["sw"] or S) + dw
        elif kind in ("wedge", "annulus", "gear"):
            it["cx"], it["cy"] = _tp((it["cx"], it["cy"]), k)
            if "r" in it:
                it["r"] = it["r"] * k
            if "r_outer" in it:
                it["r_outer"] = it["r_outer"] * k
            if "r_inner" in it:
                it["r_inner"] = it["r_inner"] * k
            if "r_root" in it:
                it["r_root"] = it["r_root"] * k
        elif kind == "holes":
            it["holes"] = scaled(it["holes"], k, dw)
        out.append(it)
    return out

# ------------------------------------------------------------------ 32 objects
def _tray(inset=0.0, top=14.4, bottom=19.4):
    """Open tray: left wall, floor, right wall (round caps make the corners)."""
    return [nline(4.0 + inset, top, 4.0 + inset, bottom),
            nline(4.0 + inset, bottom, 20.0 - inset, bottom),
            nline(20.0 - inset, bottom, 20.0 - inset, top)]


def _arrow_down(cx=12.0, top=3.2, tip=14.6, half=5.0, head=4.2):
    return [nline(cx, top, cx, tip),
            poly([(cx - head, tip - head), (cx, tip), (cx + head, tip - head)], close=False)]


def _arrow_up(cx=12.0, bottom=14.8, tip=3.4, head=4.2):
    return [nline(cx, bottom, cx, tip),
            poly([(cx - head, tip + head), (cx, tip), (cx + head, tip + head)], close=False)]


def _dots(xs, ys, r):
    return [dot(x, y, r) for x in xs for y in ys]


ICONS = []


def _th(it, sw):
    """Give an open shape an explicit stroke width (filled style thickens open strokes)."""
    it["sw"] = sw
    return it


def icon(name, usage, line, fill, line16=None, fill16=None):
    ICONS.append({"name": name, "usage": usage, "line": line, "fill": fill,
                  "line16": line16, "fill16": fill16})


icon("home", "顶部导航：回到工作台首页",
     [poly([(2.9, 11.2), (12, 3.4), (21.1, 11.2)], close=False),
      poly([(5.8, 9.4), (5.8, 20.4), (18.2, 20.4), (18.2, 9.4)], close=False),
      poly([(10.2, 20.4), (10.2, 14.6), (13.8, 14.6), (13.8, 20.4)], close=False)],
     [poly([(2.2, 11.0), (12, 2.6), (21.8, 11.0), (21.8, 21.4), (2.2, 21.4)]),
      holes(rect(9.9, 14.2, 4.2, 7.6, 0.9))])

icon("dashboard", "侧边导航：指标与看板总览",
     [rect(3.0, 3.0, 7.0, 8.0, 1.4), rect(3.0, 14.0, 7.0, 7.0, 1.4),
      rect(14.0, 3.0, 7.0, 7.0, 1.4), rect(14.0, 13.0, 7.0, 8.0, 1.4)],
     [rect(3.0, 3.0, 7.0, 8.0, 1.4), rect(3.0, 14.0, 7.0, 7.0, 1.4),
      rect(14.0, 3.0, 7.0, 7.0, 1.4), rect(14.0, 13.0, 7.0, 8.0, 1.4)])

icon("menu", "全局汉堡菜单：展开主导航",
     [nline(3.4, 6.4, 20.6, 6.4), nline(3.4, 12, 20.6, 12), nline(3.4, 17.6, 20.6, 17.6)],
     [nline(3.2, 6.2, 20.8, 6.2, 2.9), nline(3.2, 12, 20.8, 12, 2.9), nline(3.2, 17.8, 20.8, 17.8, 2.9)])

icon("search", "全局搜索：检索会员、商机与文档",
     [circle(10.6, 10.6, 6.1), nline(15.1, 15.1, 20.8, 20.8)],
     [ring(10.6, 10.6, 6.1, 3.1), nline(14.8, 14.8, 20.6, 20.6, 3.1)])

icon("filter", "列表筛选：打开条件过滤面板",
     [poly([(3.6, 5.4), (20.4, 5.4), (14.0, 12.8), (14.0, 19.2), (10.0, 20.8), (10.0, 12.8)])],
     [poly([(2.8, 4.6), (21.2, 4.6), (14.0, 12.6), (14.0, 20.2), (10.0, 22.0), (10.0, 12.6)])])

icon("sort", "列表排序：切换升序与降序",
     [nline(8, 4.6, 8, 19.4), poly([(4.2, 15.6), (8, 19.4), (11.8, 15.6)], close=False),
      nline(16, 19.4, 16, 4.6), poly([(12.2, 8.4), (16, 4.6), (19.8, 8.4)], close=False)],
     [nline(8, 4.0, 8, 20.0, 2.4), poly([(3.4, 15.4), (8, 20.0), (12.6, 15.4)], close=False),
      nline(16, 20.0, 16, 4.0, 2.4), poly([(11.4, 8.6), (16, 4.0), (20.6, 8.6)], close=False)])

icon("settings", "个人与系统设置入口",
     [gear(12, 12, 9.3, 7.6, 8, 0.30), circle(12, 12, 3.1)],
     [gear(12, 12, 10.1, 8.2, 8, 0.30), holes(circle(12, 12, 3.9))])

icon("notification", "顶部通知铃：未读消息提醒",
     [arc(12, 8.6, 6.1, 200, 340), nline(5.9, 8.6, 5.9, 16.4), nline(18.1, 8.6, 18.1, 16.4),
      nline(3.4, 16.4, 20.6, 16.4), arc(12, 18.4, 2.0, 0, 180)],
     [poly([(4.4, 16.2), (4.4, 9.4), (5.3, 6.6), (7.3, 4.6), (12, 3.6), (16.7, 4.6), (18.7, 6.6),
            (19.6, 9.4), (19.6, 16.2), (21.2, 18.0), (2.8, 18.0)]),
      arc(12, 19.2, 2.2, 10, 170, 2.0)])

icon("user", "当前用户头像与个人菜单",
     [circle(12, 7.9, 4.1), arc(12, 21.4, 7.4, 180, 360)],
     [circle(12, 7.9, 4.4), wedge(12, 21.4, 7.7, 180, 360)])

icon("user-group", "会员企业与用户组管理",
     [circle(9.2, 7.9, 4.0), arc(9.2, 21.2, 5.6, 180, 360),
      arc(16.4, 7.9, 4.0, 296, 64), arc(19.2, 21.2, 4.2, 180, 300)],
     [arc(17.2, 7.6, 4.3, 292, 52, 2.4), arc(20.0, 21.6, 4.6, 196, 288, 2.4),
      circle(8.8, 7.9, 4.4), wedge(8.8, 21.6, 6.1, 182, 358)])

icon("logout", "退出登录",
     [poly([(9.4, 20.6), (4.4, 20.6), (4.4, 3.4), (9.4, 3.4)], close=False),
      nline(9.4, 12, 20.2, 12),
      poly([(16.4, 8.2), (20.2, 12), (16.4, 15.8)], close=False)],
     [poly([(2.6, 21.6), (2.6, 2.4), (8.6, 2.4), (8.6, 5.0), (5.2, 5.0), (5.2, 19.0), (8.6, 19.0), (8.6, 21.6)]),
      poly([(15.2, 6.2), (21.0, 12.0), (15.2, 17.8), (13.6, 16.2), (16.0, 13.8), (9.0, 13.8), (9.0, 10.2),
            (16.0, 10.2), (13.6, 7.8)])])

icon("add", "新增：新建会员、联系人、项目",
     [rect(3, 3, 18, 18, 2.2), nline(7.8, 12, 16.2, 12), nline(12, 7.8, 12, 16.2)],
     [frame(3, 3, 18, 18, 1.75, 2.2), nline(7.6, 12, 16.4, 12, 2.9), nline(12, 7.6, 12, 16.4, 2.9)])

icon("edit", "编辑：修改当前记录",
     [poly([(17.4, 3.6), (20.4, 6.6), (7.9, 19.1), (3.2, 20.8), (4.9, 16.1)])],
     [poly([(17.6, 2.6), (21.4, 6.4), (8.2, 19.6), (1.8, 22.2), (4.4, 15.8)])])

icon("delete", "删除：移除记录（软删除）",
     [nline(3.4, 6.4, 20.6, 6.4),
      poly([(9.0, 6.4), (9.0, 4.9)], close=False), arc(12, 4.9, 3.0, 180, 360),
      poly([(15.0, 4.9), (15.0, 6.4)], close=False),
      poly([(5.8, 6.4), (6.7, 20.4), (17.3, 20.4), (18.2, 6.4)], close=False),
      nline(10.2, 10.4, 10.2, 17.0), nline(13.8, 10.4, 13.8, 17.0)],
     [rect(2.8, 5.2, 18.4, 2.6, 1.3),
      poly([(8.2, 5.0), (8.2, 3.8), (15.8, 3.8), (15.8, 5.0)]),
      poly([(5.6, 7.6), (18.4, 7.6), (17.4, 21.0), (6.6, 21.0)]),
      holes(rect(9.5, 10.2, 1.7, 8.0, 0.85), rect(12.8, 10.2, 1.7, 8.0, 0.85))])

icon("copy", "复制：复制链接或记录编号",
     [rect(8.6, 8.6, 12.0, 12.0, 2.0), poly([(5.0, 15.4), (3.4, 15.4), (3.4, 3.4), (15.4, 3.4), (15.4, 5.0)],
                                            close=False)],
     [frame(8.4, 8.4, 12.4, 12.4, 1.75, 2.0),
      poly([(3.4, 3.4), (15.6, 3.4), (15.6, 6.2), (6.2, 6.2), (6.2, 15.4), (3.4, 15.4)])])

icon("download", "下载：导出单个附件",
     _tray() + _arrow_down(),
     _tray(0.0, 14.0, 19.2) + [nline(12, 3.4, 12, 14.2, 2.9),
                              poly([(7.4, 10.4), (12, 15.0), (16.6, 10.4)], close=False)])

icon("upload", "上传：把文件附加到记录",
     _tray() + _arrow_up(),
     _tray(0.0, 14.0, 19.2) + [nline(12, 15.2, 12, 3.4, 2.9),
                              poly([(7.4, 7.6), (12, 3.0), (16.6, 7.6)], close=False)])

icon("import", "批量导入：表格数据入库",
     _tray(0.6, 13.6, 19.2) + _arrow_down(12, 3.0, 13.2, 4.6),
     _tray(0.0, 13.2, 19.2) + [nline(12, 2.6, 12, 12.6, 2.9),
                              poly([(7.2, 8.8), (12, 13.6), (16.8, 8.8)], close=False)])

icon("export", "批量导出：摊平表格数据",
     _tray(0.6, 13.6, 19.2) + _arrow_up(12, 13.4, 3.2, 4.6),
     _tray(0.0, 13.2, 19.2) + [nline(12, 14.0, 12, 3.0, 2.9),
                              poly([(7.2, 7.2), (12, 2.4), (16.8, 7.2)], close=False)])

icon("refresh", "刷新：重新加载当前列表",
     [arc(12, 12, 8.1, 40, 315), poly([(15.4, 2.0), (21.2, 5.4), (17.6, 11.2)], close=False)],
     [_th(arc(12, 12, 8.0, 40, 314), 3.2), poly([(15.2, 1.4), (21.4, 5.2), (17.6, 11.6)])])

icon("more-horizontal", "横向更多操作",
     [dot(5.2, 12, 1.55), dot(12, 12, 1.55), dot(18.8, 12, 1.55)],
     [dot(5.2, 12, 1.75), dot(12, 12, 1.75), dot(18.8, 12, 1.75)])

icon("more-vertical", "纵向更多操作",
     [dot(12, 5.2, 1.55), dot(12, 12, 1.55), dot(12, 18.8, 1.55)],
     [dot(12, 5.2, 1.75), dot(12, 12, 1.75), dot(12, 18.8, 1.75)])

icon("close", "关闭：撤销对话框或面板",
     [nline(6.0, 6.0, 18.0, 18.0), nline(18.0, 6.0, 6.0, 18.0)],
     [nline(5.8, 5.8, 18.2, 18.2, 3.0), nline(18.2, 5.8, 5.8, 18.2, 3.0)])

icon("check", "勾选：确认或标记完成",
     [poly([(20.4, 6.4), (9.4, 17.4), (3.6, 11.6)], close=False)],
     [poly([(20.6, 5.6), (9.4, 16.8), (3.2, 10.6)], close=False)])

icon("warning", "警告：风险提示与异常",
     [poly([(12, 3.4), (21.6, 20.2), (2.4, 20.2)]), nline(12, 9.4, 12, 14.2), dot(12, 17.2, 0.95)],
     [poly([(12, 2.2), (22.8, 21.4), (1.2, 21.4)]),
      holes(rect(11.1, 8.4, 1.8, 5.8, 0.9), circle(12, 17.6, 1.05))])

icon("info", "信息：中性说明提示",
     [circle(12, 12, 8.4), nline(12, 11.0, 12, 16.4), dot(12, 7.9, 0.95)],
     [circle(12, 12, 8.9), holes(rect(11.1, 10.8, 1.8, 6.2, 0.9), circle(12, 7.7, 1.05))])

icon("help", "帮助：打开使用说明",
     [circle(12, 12, 8.4), arc(12, 9.8, 3.1, 190, 400), nline(12, 13.6, 12, 14.9), dot(12, 17.5, 0.95)],
     [circle(12, 12, 8.9), holes(arc(12, 9.8, 3.0, 190, 398, 2.5), nline(12, 13.7, 12, 15.0, 2.5),
                                 circle(12, 17.7, 1.15))])

icon("link", "链接：复制站内页面地址",
     [arc(7.6, 12.0, 4.5, 90, 270), arc(16.4, 12.0, 4.5, 270, 450),
      nline(7.6, 12.0, 16.4, 12.0)],
     [arc(7.6, 12.0, 4.5, 90, 270, 2.9), arc(16.4, 12.0, 4.5, 270, 450, 2.9),
      nline(6.0, 12.0, 18.0, 12.0, 2.9)])

icon("external-link", "外部链接：跳转站外或合作方",
     [poly([(13.6, 3.4), (20.6, 3.4), (20.6, 10.4)], close=False),
      poly([(20.6, 3.4), (11.6, 12.4)], close=False),
      poly([(10.4, 5.4), (4.4, 5.4), (4.4, 19.6), (18.6, 19.6), (18.6, 13.6)], close=False)],
     [poly([(12.4, 2.4), (21.6, 2.4), (21.6, 11.6), (19.2, 11.6), (19.2, 6.2), (11.4, 14.0),
            (9.4, 12.0), (17.2, 4.8), (12.4, 4.8)]),
      poly([(4.4, 4.4), (10.4, 4.4), (10.4, 7.0), (7.0, 7.0), (7.0, 16.4), (16.4, 16.4),
            (16.4, 13.4), (19.0, 13.4), (19.0, 19.0), (4.4, 19.0)])])

icon("calendar", "日历：选择预约与会面日期",
     [rect(3, 5.2, 18, 15.8, 2.0), nline(3, 10.0, 21, 10.0),
      nline(8.2, 2.8, 8.2, 7.2), nline(15.8, 2.8, 15.8, 7.2)],
     [rect(3, 5.0, 18, 16.2, 2.2), nline(8.2, 2.6, 8.2, 7.4, 2.9), nline(15.8, 2.6, 15.8, 7.4, 2.9),
      holes(rect(3, 9.4, 18, 1.6))])

icon("clock", "时钟：时间与倒计时",
     [circle(12, 12, 8.4), nline(12, 6.8, 12, 12.4), nline(12, 12.2, 16.0, 14.4)],
     [ring(12, 12, 8.4, 3.0), nline(12, 6.8, 12, 12.4, 2.4), nline(12, 12.2, 16.0, 14.4, 2.4)])

icon("lock", "锁定：权限控制与私有数据",
     [rect(4.6, 10.4, 14.8, 10.4, 1.8), arc(12, 10.4, 4.2, 180, 360), nline(12, 14.6, 12, 16.8)],
     [rect(4.4, 10.2, 15.2, 10.8, 2.0), arc(12, 10.4, 4.4, 180, 360, 3.1),
      holes(circle(12, 15.2, 1.35), rect(11.2, 15.0, 1.6, 3.4, 0.8))])
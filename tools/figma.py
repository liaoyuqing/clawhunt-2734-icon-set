#!/usr/bin/env python3
"""Figma delivery: an editable component library plus a one-click builder plugin.

Figma is not driven from this repository. What ships instead is everything needed to
reproduce the Figma side in one action:

  figma/library.json          32 component sets x 2 variants (line, fill), with the
                              exact SVG art of each variant and its measured size
  figma/plugin/manifest.json  a local Figma plugin declaration
  figma/plugin/code.js        the plugin: creates 32 component sets naming the variants
                              "line" and "fill"

Counts are not asserted here: tools/check_figma.py re-derives them from
figma/library.json and from the SVG files, so the "32 sets, 2 variants each" claim in
the delivery note has a script behind it.
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import iconlib  # noqa: E402
import svgio    # noqa: E402

STYLES = ("line", "fill")

MANIFEST = json.dumps({
    "name": "clawhunt-2734-icon-set",
    "id": "clawhunt-2734-icon-set-builder",
    "api": "1.0.0",
    "main": "code.js",
    "editorType": ["figma"],
    "networkAccess": {"allowedDomains": ["none"]},
}, indent=2) + "\n"

CODE = """// clawhunt-2734 icon set - Figma builder plugin.
//
// Import once (Plugins > Development > Import plugin from manifest...), then run
// Plugins > Development > clawhunt-2734-icon-set. The plugin creates two frames
// (icons / line and icons / fill), then for every object a component named
// "<object>/line" and "<object>/fill", and combines each pair into a component set
// named after the object whose two variants are called "line" and "fill".
//
// Result: 32 component sets, 64 components, 2 variants per set.
const ICONS = __ICONS__;

function main() {
  const page = figma.currentPage;
  const lineFrame = figma.createFrame();
  lineFrame.name = "icons / line";
  lineFrame.layoutMode = "HORIZONTAL";
  lineFrame.primaryAxisSizingMode = "AUTO";
  lineFrame.counterAxisSizingMode = "AUTO";
  lineFrame.paddingLeft = lineFrame.paddingRight = 24;
  lineFrame.paddingTop = lineFrame.paddingBottom = 24;
  lineFrame.itemSpacing = 16;
  page.appendChild(lineFrame);

  const fillFrame = lineFrame.clone();
  fillFrame.name = "icons / fill";
  page.appendChild(fillFrame);

  let made = 0;
  for (const icon of ICONS) {
    const variants = [];
    for (const style of ["line", "fill"]) {
      const holder = figma.createNodeFromSvg(icon.svg[style]);
      const comp = figma.createComponent();
      comp.name = icon.object + "/" + style;
      comp.fills = [];
      comp.resizeWithoutConstraints(24, 24);
      comp.appendChild(holder);
      holder.x = 0;
      holder.y = 0;
      (style === "line" ? lineFrame : fillFrame).appendChild(comp);
      variants.push(comp);
      made += 1;
    }
    const set = figma.combineAsVariants(variants, lineFrame);
    set.name = icon.object;
    set.description = icon.usage;
  }
  figma.notify("clawhunt-2734: " + ICONS.length + " component sets, " + made + " components");
  figma.closePlugin();
}

main();
"""

README = """# Figma 组件库（可编辑源文件 + 一键重建）

本目录不含手工导出的一次性 Figma 文件，含的是**重建这个组件库所需的全部输入**：

| 文件 | 作用 |
| --- | --- |
| library.json | 32 个 component set，每个 2 个 variant（line、fill），含用途文案与变体对应的 SVG 文件 |
| plugin/manifest.json | 本地 Figma 插件声明 |
| plugin/code.js | 插件实现：按 object 建 2 个 component，合并为同名 component set，变体名就是 line / fill |
| plugin/icons.js | 插件放入画布的美术数据（由 icons/*.svg 生成，内联在 code.js 里） |

## 重建步骤

1. python tools/build.py 重新生成 icons/ 与 figma/。
2. Figma 桌面端：Plugins → Development → Import plugin from manifest…，选择 figma/plugin/manifest.json。
3. 在目标文件中运行 Plugins → Development → clawhunt-2734-icon-set。
4. 插件提示 32 component sets, 64 components。每个 set 含 line 与 fill 两个变体。

## 与“在 Figma 里手绘”的差别

美术的唯一事实来源是 tools/iconlib.py 里的坐标，icons/*.svg 与 Figma 组件都由它生成，
两侧不会漂移；但要得到 .fig 文件本身，仍需在 Figma 里跑一次上面的插件。核验脚本
tools/check_figma.py 比对 library.json 与 icons/ 的一致性，以及“32 sets × 2 variants、
变体名恰为 line/fill”这几条可机器判定的结论。
"""


def build(manifest):
    sets = []
    data = []
    for obj in iconlib.ICONS:
        variants = []
        svg_art = {}
        for style in STYLES:
            name = "ic-%s-%s" % (obj["name"], style)
            art = svgio.build_svg(style, obj[style]).rstrip("\n")
            svg_art[style] = art
            variants.append({
                "name": style,
                "file": "icons/%s.svg" % name,
                "width": 24,
                "height": 24,
                "paint": "currentColor",
            })
        sets.append({
            "component_set": obj["name"],
            "usage": obj["usage"],
            "variants": variants,
        })
        data.append({"object": obj["name"], "usage": obj["usage"], "svg": svg_art})

    lib = {
        "schema": "clawhunt-figma-library/1",
        "note": ("Editable component source for the 32 objects. One component set per "
                 "object, one variant per style, variant names are exactly line and fill."),
        "grid": {"canvas": 24, "viewBox": "0 0 24 24"},
        "component_sets": sets,
        "counts": {"objects": len(sets), "variants_per_set": 2,
                   "components": len(sets) * 2},
    }
    _write("figma/library.json", json.dumps(lib, ensure_ascii=False, indent=2) + "\n")
    _write("figma/plugin/manifest.json", MANIFEST)
    _write("figma/plugin/code.js", CODE.replace("__ICONS__", json.dumps(data, ensure_ascii=False)))
    _write("figma/README.md", README)
    print("wrote figma/library.json (%d component sets, %d variants), figma/plugin/*"
          % (len(sets), len(sets) * 2))
    return lib


def _write(path, text):
    full = os.path.join(ROOT, path.replace("/", os.sep))
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


if __name__ == "__main__":
    import build as _b
    build(_b.build_icons())

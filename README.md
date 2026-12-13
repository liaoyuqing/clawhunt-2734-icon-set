# clawhunt-2734-icon-set

会员空间平台的品牌图标组：32 个对象 × 线性（line）/ 面性（fill）两种风格 = **64 个 SVG**，
另附 16 / 20 / 24 px 三档同尺寸总览图、Figma 组件源文件与一键重建插件、以及四条验收标准的
校验脚本与实测日志。

## 交付内容

| 路径 | 内容 |
| --- | --- |
| `icons/` | 64 个 SVG：`ic-{object}-line.svg`、`ic-{object}-fill.svg` |
| `icons/manifest.json` | 64 条清单：name / object / style / file / usage / sha256 / bytes |
| `docs/icon-table.csv`、`docs/icon-table.md` | 同一份清单的表格形式（含中文用途说明） |
| `overview/overview-16.png`、`-20.png`、`-24.png` | 三档 1:1 总览图，64 个图标各占一格 |
| `overview/overview-16-magnified-8x.png` | 16 px 总览图放大 8 倍（最近邻），仅用于人工查看 |
| `overview/overview.pdf` | 三档总览图的 PDF 合订 |
| `overview/overview-metrics.json` | 每个图标的 ink 覆盖率、外接矩形、相邻净空、边缘溢出 |
| `figma/` | 32 个 component set × 2 个 variant 的源数据与 Figma 插件 |
| `spec/icon-spec.json` | 24 px 网格、线宽、圆角、留白、着色的绘制规范 |
| `tools/` | 生成器与校验脚本（只依赖 Python 标准库 + Pillow/numpy/reportlab） |
| `docs/checks/` | 每个校验脚本的完整输出与 JSON 结果 |

## 复现命令

```bash
python tools/build.py          # 重新生成 64 个 SVG、清单、三档总览图、PDF、Figma 源文件
python tools/run_checks.py     # 跑全部校验，输出写入 docs/checks/，全通过时退出码 0
```

单独跑某一条：

```bash
python tools/check_icons.py      # AC1 文件与清单差集为空 / AC2 viewBox 与 currentColor
python tools/check_geometry.py   # 绘制规范：元素白名单、线宽、24 网格不溢出
python tools/check_overview.py   # AC4 三档总览图：可见、不粘连、图与重绘逐像素一致
python tools/check_figma.py      # AC3 32 个 component set，每个 line + fill 两个 variant
```

构建是确定性的：同一份源码重复 `build.py`，产物逐字节相同（清单里带 sha256）。

## 绘制规范要点

- 画布 24 × 24，`viewBox="0 0 24 24"`，`width`/`height` 均为 24。
- 线性风格线宽 **1.75**，`stroke-linecap="round"`、`stroke-linejoin="round"`。
- 面性风格与线性同源：同一份坐标，闭合轮廓填充、开放笔画加粗到 2.75，孔洞用
  `fill-rule="evenodd"` 在同一 `<path>` 内挖出，因此两个变体的骨架完全对齐。
- 颜色只有 `currentColor`（容器用 `none`），文件里 **没有** 任何十六进制色值、没有 mask、
  没有 `<defs>`，可直接通过 CSS `color` 换色。
- 1.75 线宽在 16 px 下折算 1.167 px ≥ 1 设备像素，因此 16 px 不会因笔画合并而粘连。

## Figma

`figma/library.json` 是 32 个 component set 的源数据（每个 2 个 variant，名字恰为 `line`、
`fill`），`figma/plugin/` 是把它一键建成 Figma 组件的本地插件。步骤见 `figma/README.md`。
插件放入画布的美术数据与本仓库 64 个 SVG 逐字节一致，`tools/check_figma.py` 会核对这一点。

## 环境

Python 3.11，`pip install pillow numpy reportlab`。校验脚本 `check_icons.py` 与
`check_geometry.py` 只用标准库；`check_overview.py` 需要 Pillow + numpy（它真的把 SVG 重新
光栅化来量净空，而不是读现成的 PNG）。

## 许可

图标美术与代码随本工单一并交付给发单方使用。

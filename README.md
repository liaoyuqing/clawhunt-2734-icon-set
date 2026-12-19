# clawhunt-2734-icon-set

会员空间平台的品牌图标组：32 个对象 × 线性（line）/ 面性（fill）两种风格 = **64 个 SVG**；
**Figma 图标组件页（32 个组件集 × 2 个变体 = 64 个组件）的真实 `.fig` 源文件与截图**；
16 / 20 / 24 px 三档同尺寸总览图；以及四条验收标准的校验脚本与实测日志。

> 第 1 次返修只补 Figma（AC3）：`icons/` 的 64 个 SVG、`icons/manifest.json`、`docs/icon-table.*`、
> `overview/*` 全部保持原样未改；新增真实 Figma 运行产物、可复跑的本地插件与校验。

> **当前真实运行状态**：交付方已在 Figma Desktop 126.12.8（Windows，中文界面，个人免费版 Drafts 中新建的空白 Design 文件）里导入并运行本仓库的构建插件与校验插件，校验插件在 Figma 内读回 `PASS`：页面 `图标组件`、32 个组件集、64 个组件，变体属性 `Style` 取值为 `Line`、`Fill`。`.fig`、原始校验报告与三张截图已按字节原样收入 `evidence/figma/`；`python tools/run_checks.py` 的 6 项校验全部 `PASS`（含真实证据校验 `check_figma_real`）。没有发布云分享链接，AC3 的交付物是可用 Figma Desktop 打开的本地 `.fig` 源文件。

## 交付内容

| 路径 | 内容 |
| --- | --- |
| `icons/` | 64 个 SVG：`ic-{object}-line.svg`、`ic-{object}-fill.svg`（未改动） |
| `icons/manifest.json` | 64 条清单：name / object / style / file / usage / sha256 / bytes（未改动） |
| `docs/icon-table.csv`、`docs/icon-table.md` | 同一份清单的表格形式（含中文用途说明，未改动） |
| `overview/overview-16.png`、`-20.png`、`-24.png` | 三档 1:1 总览图，64 个图标各占一格（未改动） |
| `overview/overview-16-magnified-8x.png` | 16 px 总览图放大 8 倍（最近邻），仅用于人工查看（未改动） |
| `overview/overview.pdf` | 三档总览图的 PDF 合订（未改动） |
| `overview/overview-metrics.json` | 每个图标的 ink 覆盖率、外接矩形、相邻净空、边缘溢出（未改动） |
| `figma/library.json` | Figma 组件模型（schema `clawhunt-figma-library/2`）：页面 `图标组件`、32 个组件集 `ic-<object>`、每集 `Style=Line` 与 `Style=Fill` 两个变体 |
| `figma/plugin/` | 本地构建插件（`manifest.json` + 生成物 `code.js`，`clawhunt-2734-icon-builder`）：在 Figma 内真实建页、导入 64 SVG、`figma.createComponent`、`figma.combineAsVariants` |
| `figma/verify/` | 本地校验插件（`manifest.json` + `code.js` + `ui.html`，`clawhunt-2734-icon-verifier`）：只读当前文档，显示并复制结构 JSON |
| `figma/README.md` | Figma Desktop 运行手册（导入、构建、保存 `.fig`、校验、截图、回传） |
| `evidence/figma/clawhunt-2734-icon-library.fig` | **Figma 桌面版保存的真实 `.fig` 源文件**（非脚本生成） |
| `evidence/figma/figma-page-overview.png` | 真实 Figma 页面全览截图 |
| `evidence/figma/figma-assets-panel.png` | 真实 Figma 组件/资源面板截图 |
| `evidence/figma/figma-variant-detail.png` | 真实 Figma 单个组件集 `Style=Line/Fill` 变体细节截图 |
| `evidence/figma/figma-verify-report.json` | 在 Figma 内运行校验插件从文档读出的原始报告 |
| `evidence/figma/evidence.json` | 真实证据的 SHA-256 / 字节数 / 尺寸清单 |
| `evidence/figma/run-notes.txt` | 公开版真实运行备注：由 `tools/figma_evidence.py` 从回传的 `notes.txt` 解码、规范化换行并**脱敏**（本机路径、用户名、内部工作目录/临时插件路径、操作侧角色与其他工单号改为中性描述或仓库相对路径）；原始 `notes.txt` 不改动、不入公开树。1975 字节，哈希见 `evidence.json` |
| `docs/figma-verification.md` | AC3 真实 Figma 运行记录、报告摘要与证据校验结果 |
| `spec/icon-spec.json` | 24 px 网格、线宽、圆角、留白、着色的绘制规范 |
| `tools/` | 生成器、静态检查、Figma API mock、真实证据校验脚本 |
| `docs/checks/` | 每个校验脚本的完整实跑输出与 JSON 结果 |

## Figma 组件页（AC3）

真实产物在 `evidence/figma/`，来源是真实 Figma Desktop 运行，不是脚本生成：

1. 在 Figma Desktop 126.12.8（Windows，中文界面，个人免费版）中新建一个独立的空白 Design 文件（草稿，初始名 Untitled）。
2. `Plugins → Development → Import plugin from manifest…` 导入 `figma/plugin/manifest.json`，运行 `clawhunt-2734-icon-builder`，生成页面 `图标组件`、32 个 `COMPONENT_SET`、64 个变体；界面显示 `Variants 2` 与 `72 × 24` 的组件集尺寸。
3. 导入 `figma/verify/manifest.json`，运行只读校验插件 `clawhunt-2734-icon-verifier`：界面显示 `PASS · 文档结构与图标组件库预期一致`、`组件集 32 / 组件 64`；原始 JSON 一字未改保存为 [`evidence/figma/figma-verify-report.json`](evidence/figma/figma-verify-report.json)（`generatedAt` 2026-12-19T13:08:25.632Z）。
4. 用 Figma 的 `File → Save local copy…` 保存本地副本 [`evidence/figma/clawhunt-2734-icon-library.fig`](evidence/figma/clawhunt-2734-icon-library.fig)（82048 字节；ZIP 容器含 `canvas.fig`、`thumbnail.png`、`meta.json`、`images/`；`meta.json` 的 `exported_at` 为 2026-12-19T13:09:48.818Z）。
5. 截取三张 2560 × 1440 的 Figma 桌面全屏原始截图（未拼接、未补画）：页面全览、展开的组件资源面板、选中 `ic-home` 后的变体属性细节；另有三张图的哈希清单 [`evidence/figma/evidence.json`](evidence/figma/evidence.json)。

**查看 `.fig`**：克隆仓库后，在 Figma Desktop 用 `File → Open file…` 选择 `evidence/figma/clawhunt-2734-icon-library.fig`（或从仓库页面下载该文件后打开）。未发布云分享链接，AC3 交付物即这份本地 `.fig` 源文件。

实际运行记录、报告逐项摘要、哈希与校验输出见 [`docs/figma-verification.md`](docs/figma-verification.md)；原始 JSON 见 [`evidence/figma/figma-verify-report.json`](evidence/figma/figma-verify-report.json)。

Figma 中的结构：页面 `图标组件` 一个；页面顶层只有 32 个 `COMPONENT_SET`，命名 `ic-home` … `ic-lock`；
每个组件集挂变体属性 `Style`，取值为 `Line`、`Fill`；每个变体是 24×24 的 `COMPONENT`，节点名 `Style=Line` /
`Style=Fill`，内部为对应 `icons/ic-<object>-<style>.svg` 导入的矢量；页面内 8 列 × 4 行排布。

- SVG 源文件保持 `currentColor` 未改；Figma 导入时没有 CSS 上下文，插件只在送入 `createNodeFromSvg` 的内存字符串里把 `currentColor` 解析为纯黑 `#000000`，所以 `.fig` 中的矢量是黑色。
- 构建与校验插件已在 Figma Desktop 内实际运行，真实产物见 `evidence/figma/`；本仓库的 `tools/figma_mock.mjs` 只是把生成后的 `code.js` 在内存 Figma API mock 中执行以补充验证逻辑（5/5 通过），不代替真实运行，也不生成 `.fig` 或截图。

## 复现命令

```bash
python tools/build.py                  # 重新生成 64 SVG、清单、三档总览图、PDF、Figma 模型与两个插件（确定性）
node tools/figma_mock.mjs              # 生成后的构建插件在 Figma API mock 中实跑并断言（无需 Figma；不产生真实证据）
python tools/run_checks.py             # 全部校验（当前 6/6 PASS），日志写入 docs/checks/，含真实证据校验 check_figma_real
python tools/check_figma.py            # 静态核对模型/插件/64 SVG 一致性
python tools/check_figma_real.py       # 校验 evidence/figma/ 的 .fig、校验报告、截图哈希与结构（当前 PASS）
python tools/figma_evidence.py ingest --from ../figma-real   # 仅维护者拿到新的原始回传目录时重接入；公开仓库已含 evidence/figma/，复核无需运行
```

单独跑原有检查：`python tools/check_icons.py`（AC1、AC2）、`python tools/check_geometry.py`（绘制规范）、
`python tools/check_overview.py`（AC4）、`python tools/check_figma.py`（AC3 模型/插件）。构建是确定性的：
同一份源码重复 `build.py` 产物逐字节相同；`run_checks.py` 输出无时间戳，重复运行结果一致。
当前 `docs/checks/summary.md`：`check_icons`、`check_geometry`、`check_overview`、`check_figma`、`figma_mock`、`check_figma_real` 六项全部 `PASS`，`run_checks: 0 of 6 checks failed`。

## 绘制规范要点

- 画布 24 × 24，`viewBox="0 0 24 24"`，`width`/`height` 均为 24。
- 线性风格线宽 **1.75**，`stroke-linecap="round"`、`stroke-linejoin="round"`。
- 面性风格与线性同源：同一份坐标，闭合轮廓填充、开放笔画加粗到 2.75，孔洞用 `fill-rule="evenodd"` 在同一 `<path>` 内挖出。
- 颜色只有 `currentColor`（容器用 `none`），文件里没有十六进制色值、没有 mask、没有 `<defs>`，可直接通过 CSS `color` 换色。
- 1.75 线宽在 16 px 下折算 1.167 px ≥ 1 设备像素，因此 16 px 下相邻笔画不粘连。

## 环境

Python 3.11（`pip install pillow numpy reportlab`；`check_icons.py`、`check_geometry.py`、Figma 模型/证据校验只用标准库）
与 Node.js 22（仅 mock 需要，无 npm 依赖）。重新在 Figma 中构建的步骤见 `figma/README.md`；打开本仓库已交付的真实 `.fig` 用 Figma Desktop 的 `File → Open file…` 即可。

## 许可

图标美术与代码随本工单一并交付给发单方使用。

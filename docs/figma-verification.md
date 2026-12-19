# AC3 真实 Figma 运行与证据校验记录

> 本文件汇总交付方在真实 Figma Desktop 中运行本仓库两个本地插件、保存 `.fig`、导出面板截图及仓库工具校验的结果。原件按字节保存在 `evidence/figma/`；本文件只是索引与摘要，不替代原始报告、源文件与截图。文中记录的是交付方的实跑与自检，不等于买方验收。

## 1. 运行环境与操作记录

| 项 | 实际记录 |
| --- | --- |
| 客户端 | Figma Desktop 126.12.8，Windows（中文界面），个人免费版 |
| 文档 | 在 Figma 中新建的独立云 Design 文件，初始名 `Untitled`，位于 Drafts / Free，与其他工单文档分开 |
| 构建插件 | `Plugins → Development → Import plugin from manifest…` 导入 `figma/plugin/manifest.json`，运行 `clawhunt-2734-icon-builder` |
| 构建结果 | 运行完成，生成页面 `图标组件` 与 32 个 `COMPONENT_SET` 节点；界面显示 `Variants 2`、`Dimensions 72 × 24`（单个组件集的尺寸） |
| 校验插件 | 导入 `figma/verify/manifest.json`，运行只读插件 `clawhunt-2734-icon-verifier` |
| 校验界面 | 显示 `PASS · 文档结构与图标组件库预期一致`、`组件集 32 / 组件 64`；报告通过弹窗文本框原样复制保存，未手工编辑 |
| 保存源文件 | 在 Figma 中用 `File → Save local copy…` 保存本地副本 `clawhunt-2734-icon-library.fig`（原件 82048 字节） |
| 云分享 | 未创建公开云分享链接。AC3 以本地 `.fig` 源文件交付；操作侧留在 Figma 云端的草稿不属于交付物 |

`.fig` 是 Figma 保存出的原始本地副本，不是脚本拼装的文件。它是 ZIP 容器，条目为 `canvas.fig`、`thumbnail.png`、`meta.json`、`images/`（目录项）；其中 `meta.json` 记录的 `file_name` 为 `Untitled`、`exported_at` 为 `2026-12-19T13:09:48.818Z`。

## 2. Figma 内校验插件的原始报告摘要

报告来自在 Figma 中运行的校验插件，由插件从当前文档节点树只读采集后写出；原始文件为 `evidence/figma/figma-verify-report.json`。

| 报告字段 | 实际读回值 |
| --- | --- |
| `schema` / `plugin` / `apiVersion` | `clawhunt-figma-verify/1` / `clawhunt-2734-icon-verifier` / `1.0.0` |
| `generatedAt` | `2026-12-19T13:08:25.632Z` |
| `pageCount` / `pageNames` | `1` / `["图标组件"]` |
| `iconPage.name` | `图标组件` |
| `iconPage.topLevelTypes` | `{"COMPONENT_SET": 32}`（页面顶层只有组件集，没有游离的顶层 `COMPONENT`） |
| `iconPage.componentSetCount` | `32`，与 `componentSetNames` / `componentSets` 长度一致 |
| `iconPage.componentSetNames` | `ic-home`、`ic-dashboard`、`ic-menu`、`ic-search`、`ic-filter`、`ic-sort`、`ic-settings`、`ic-notification`、`ic-user`、`ic-user-group`、`ic-logout`、`ic-add`、`ic-edit`、`ic-delete`、`ic-copy`、`ic-download`、`ic-upload`、`ic-import`、`ic-export`、`ic-refresh`、`ic-more-horizontal`、`ic-more-vertical`、`ic-close`、`ic-check`、`ic-warning`、`ic-info`、`ic-help`、`ic-link`、`ic-external-link`、`ic-calendar`、`ic-clock`、`ic-lock`，共 32 个，与 `figma/library.json` 的 32 个对象一一对应 |
| `issues` | `[]`（空） |
| `summary.componentSets` / `summary.components` | `32` / `64` |
| `summary.variantProperty` / `summary.variantValues` | `Style` / `["Line", "Fill"]` |
| `summary.pass` | `true` |

逐组件集核对（由 `tools/check_figma_real.py` 对原始报告重新推导，不只读 `summary`）：

- 32 个组件集均为 `COMPONENT_SET`，名称唯一且与模型一致，`description` 均带对应中文用途说明。
- 每个组件集的 `variantGroupProperties` 只有 `Style` 一个属性，其 `values` 恰为 `Fill` 与 `Line`。
- 每个组件集恰有 2 个 `COMPONENT` 子节点，名称为 `Style=Line` 与 `Style=Fill`；全部 64 个变体 `width=24`、`height=24`、`visible=true`，带有矢量类后代且 `paintedShapes ≥ 1`。
- 以报告中的 `ic-home` 为例：`Style=Line` 的 `descendantTypes` 为 `FRAME 1 + VECTOR 3`、`paintedShapes=3`；`Style=Fill` 为 `FRAME 1 + VECTOR 1`、`paintedShapes=1`。

属性名与取值的大小写以 Figma 实际读回为准：属性 `Style`，值 `Line`、`Fill`（首字母大写）；这与提案中按 `style=line|fill` 描述的是同一个含义，节点名称相应为 `Style=Line` / `Style=Fill`。

## 3. 原始截图（真实 Figma 桌面截图，未修图）

三张均为 2560 × 1440 PNG，由 Figma Desktop 窗口全屏捕获，未拼接、未补画、未调色。

| 文件 | 字节 | 画面记录（来自运行备注） |
| --- | --- | --- |
| `figma-page-overview.png` | 329261 | 页面 `图标组件` 全览；`Shift+1` 适配画布后 32 个组件集全部可见 |
| `figma-assets-panel.png` | 302104 | 左侧资源面板 `Assets → Created in this file` 展开，截图中可见命名组件条目如 `ic-add`、`ic-calendar`、`ic-check`、`ic-clock`、`ic-close`、`ic-copy`，同时可见画布中的组件；面板内容为截图当时的视口范围 |
| `figma-variant-detail.png` | 322294 | 选中 `ic-home`，右侧属性面板显示 `Properties` 下 `Style · Line, Fill` 与 `2 Variants`，画布显示该组件集的两种变体 |

备注：在完成资源面板与变体查看后，操作侧用了一个不在本仓库内的临时辅助插件，只做“选中 `ic-home` 并缩放到该节点”以截取变体细节图；它没有创建或修改任何设计节点。构建成功瞬间的提示未单独截图（选填项），构建结果由页面、组件集、校验报告与三张截图共同体现。

## 4. 原始产物与哈希清单

`python tools/figma_evidence.py ingest --from <figma-real 目录>` 校验通过后，把 `.fig`、校验报告与三张截图按字节复制进 `evidence/figma/`，并把 SHA-256、字节数、PNG 尺寸写入 `evidence/figma/evidence.json`。`notes.txt` 是操作侧运行备注，原件留在回传目录、不修改、不入公开树；工具只在写入公开副本 `evidence/figma/run-notes.txt` 时解码、规范化换行为 LF 并脱敏：工作站上的 Figma 安装路径与用户名、内部仓库绝对路径、内部临时辅助插件路径、操作侧角色与其他工单号，改写为中性的 Windows 工作站/操作方描述、仓库相对路径 `figma/.../manifest.json` 或“仓库外的临时辅助插件”等（见 `tools/figma_evidence.py` 的 `sanitize_notes`）。实质运行事实、日期与时间、字节数与报告字段保持不变。`evidence.json` 的 `notes` 对象记录公开副本哈希/字节（`sanitized: true`）及来源原件哈希/字节；`check_figma_real.py` 核对副本哈希/字节并扫描本机路径、用户名等泄漏模式。收入后的 `.fig`、报告与三张截图经 `Get-FileHash -Algorithm SHA256` 对照，与回传原件哈希一致。

| 文件（`evidence/figma/`） | 字节 | SHA-256 |
| --- | --- | --- |
| `clawhunt-2734-icon-library.fig` | 82048 | `0b41e340650428f7175b6f648c20083d962fdc74a8df5544ee672659a5af6cac` |
| `figma-verify-report.json` | 35666 | `7b873261c93044df5b34d7294f61010d9d4697c327de1c712ca8fb7c17f70473` |
| `figma-page-overview.png` | 329261 | `6725811603cd7a5eb0944a485fe6b64521a22eab28d26672b586d3f41b3a5f9f` |
| `figma-assets-panel.png` | 302104 | `ad9120204dce78242c81e965ec81f7098c9aa7e5626c6fba49c7b10f55ff579c` |
| `figma-variant-detail.png` | 322294 | `4e79e5220949c44d212352aaf70751487d4afc5b431d785cb11660890f718746` |
| `run-notes.txt`（脱敏公开副本） | 1975 | `4fd87df305fd37235971247adb0624b784dcb0e66482ab7001591c101fa43ced` |

`notes.txt` 原件（在回传目录 `figma-real/`，不在公开树、未改动）：2074 字节，SHA-256 `e7c674175040cb11cbf671115f112a4c2a7ed37c164721a615efe7e0a7612bed`。公开副本的 1975 字节与 `4fd8…3ced` 哈希、来源原件 2074 字节与 `e7c6…2bed` 哈希都记录在 `evidence.json` 的 `notes` 对象中。

## 5. 实跑校验输出

在仓库根目录，Python 3.11.9、Node.js 22.22.2（Windows PowerShell）：

```
$ python tools/figma_evidence.py ingest --from <figma-real 目录>
ingested real Figma evidence into evidence/figma/
  page: 图标组件
  component sets: 32, components: 64, variant property: Style = Line/Fill
  .fig: 82048 bytes, sha256 0b41e340650428f7175b6f648c20083d962fdc74a8df5544ee672659a5af6cac, container zip
  screenshot page-overview  figma-page-overview.png  2560x1440  329261 bytes  sha256 6725811603cd7a5eb0944a485fe6b64521a22eab28d26672b586d3f41b3a5f9f
  screenshot assets-panel   figma-assets-panel.png  2560x1440  302104 bytes  sha256 ad9120204dce78242c81e965ec81f7098c9aa7e5626c6fba49c7b10f55ff579c
  screenshot variant-detail figma-variant-detail.png  2560x1440  322294 bytes  sha256 4e79e5220949c44d212352aaf70751487d4afc5b431d785cb11660890f718746
  report generatedAt: 2026-12-19T13:08:25.632Z
  report sha256: 7b873261c93044df5b34d7294f61010d9d4697c327de1c712ca8fb7c17f70473
  notes (sanitized public copy): run-notes.txt, 1975 bytes, sha256 4fd87df305fd37235971247adb0624b784dcb0e66482ab7001591c101fa43ced
wrote evidence/figma/evidence.json
exit code 0
```

```
$ python tools/run_checks.py
[PASS] check_icons  check_icons: 0 error(s)
[PASS] check_geometry  check_geometry: 0 error(s) across 64 files
[PASS] check_overview  check_overview: 0 error(s)
[PASS] check_figma  check_figma: 0 error(s)
[PASS] figma_mock  NOTE: mock exercises generated code against an in-memory API; real Figma evidence is checked separately by tools/check_figma_real.py.
[PASS] check_figma_real  check_figma_real: 0 error(s) - real Figma Desktop evidence present and consistent with the model

run_checks: 0 of 6 checks failed
exit code 0
```

`check_figma_real` 的完整日志（`docs/checks/check_figma_real.log`）：

```
  ok    .fig clawhunt-2734-icon-library.fig: 82048 bytes, container zip, sha256 matches
        container entries: canvas.fig, images/, meta.json, thumbnail.png
  ok    verifier report: page 图标组件; 32 component sets; 64 components; Style = Line | Fill; no issues
        generatedAt 2026-12-19T13:08:25.632Z; all 32 sets carry their usage description
        pageCount=1 pageNames=['图标组件'] topLevelTypes={'COMPONENT_SET': 32}
  ok    screenshot page-overview  figma-page-overview.png: 2560x1440, 329261 bytes, sha256 matches
  ok    screenshot assets-panel   figma-assets-panel.png: 2560x1440, 302104 bytes, sha256 matches
  ok    screenshot variant-detail figma-variant-detail.png: 2560x1440, 322294 bytes, sha256 matches
  ok    notes run-notes.txt: 1975 bytes, sha256 matches, sanitized public copy (no local paths or operator ids)

check_figma_real: 0 error(s) - real Figma Desktop evidence present and consistent with the model

[check_figma_real] exit code 0
```

`figma_mock.mjs` 的 5/5 通过是把生成后的插件代码放进内存 Figma API mock 执行的补充逻辑校验，不产生 `.fig`、截图或校验报告；真实运行证据以上面的 Figma 原件为准。完整 JSON 见 `docs/checks/figma-real.json`、`docs/checks/figma-mock.json`，汇总见 `docs/checks/summary.md`。

## 6. 复核方式

- 看真实产物：在仓库中打开 `evidence/figma/clawhunt-2734-icon-library.fig` 并下载，在 Figma Desktop 中用 `File → Open file…` 打开本地副本；三张 PNG 可直接查看；报告 JSON 可直接阅读或重新跑下面的命令。
- 不开 Figma 的机器校验：克隆公开仓库后运行 `python tools/run_checks.py`；它只依赖 Python 3.11（`check_overview.py` 需要 Pillow、numpy）与 Node.js（mock），`check_figma_real.py` 只用标准库。公开仓库已包含 `evidence/figma/`，不需要原始回传目录。
- 单独重验真实证据：`python tools/check_figma_real.py`，或 `python tools/figma_evidence.py check`；两者只在 `.fig`、报告、三张截图、公开 `run-notes.txt` 脱敏副本的哈希/字节/泄漏扫描与模型全部相符时退出 0。
- 只在拿到新的原始回传目录、需要重新接入时才运行 `python tools/figma_evidence.py ingest --from <figma-real 目录>`；它会用回传原件覆盖 `evidence/figma/` 的 `.fig`、报告与截图，并重新生成脱敏公开副本 `run-notes.txt` 与哈希清单；不会修改回传目录里的 `notes.txt`。

## 7. 证据边界

1. 未发布公开云分享链接，也没有 Figma 文件 key 或 REST 响应；AC3 的源文件交付是本地 `.fig` 原件。因此提案中提到的 REST 拉取改为在 Figma 内部运行的只读校验插件读回节点树，报告字段与该结构断言等价。
2. 校验报告的 `generatedAt`（13:08:25Z）早于 `.fig` 保存时间 `exported_at`（13:09:48Z）：报告读回的是已经构建好的 Figma 文档，`.fig` 是同一文档随后保存的本地副本。当前记录没有保存后从磁盘重开 `.fig` 的复验，也没有构建成功提示的单独截图（属选填）；如需更强保证，可在 Figma Desktop 重开 `evidence/figma/clawhunt-2734-icon-library.fig` 后再运行校验插件复核。
3. `.fig` 内的图标为黑色：导入时插件只在内存串里把 `currentColor` 解析为 `#000000`，仓库 64 个 SVG 源文件仍为 `currentColor`，未改。
4. 截图是操作当时 Figma 桌面窗口的视口记录；组件资源面板截图只展示展开列表的可见部分，32 个组件集的完整枚举以校验报告与 `.fig` 为准。
5. 以上只说明交付方已在真实 Figma Desktop 中运行并自检通过，不代表买方已经验收通过。

# Figma 组件库运行手册（Figma Desktop 本地插件）

> 本文件由 `tools/figma.py` 从 `tools/figma_templates/README.md` 生成，请改模板。
>
> 当前状态（2026-12-19）：交付方已在 Figma Desktop 126.12.8（Windows，中文界面，个人免费版）新建的空白 Design 文件中实际运行下列构建插件与校验插件，得到页面 `图标组件`、32 个组件集、64 个组件（变体属性 `Style` = `Line` / `Fill`），并保存真实 `.fig` 与三张 2560 × 1440 全屏截图。真实产物已收入 `evidence/figma/`，`python tools/run_checks.py` 6/6 PASS（含 `check_figma_real`）。详见 `docs/figma-verification.md`。未发布云分享链接，交付为本地 `.fig` 源文件。

## 1. 产物与预期

| 项 | 预期 |
| --- | --- |
| 页面 | 1 个，名称为 `图标组件`（在全新设计文件里运行时复用并重命名空白起始页） |
| 组件集 Component set | 32 个，命名 `ic-<object>`（如 `ic-home`、`ic-more-horizontal`），对象集合与 `icons/manifest.json` 的 32 个对象一一对应 |
| 变体 Component | 每个组件集 2 个，节点名 `Style=Line` 与 `Style=Fill`；Figma 将其识别为变体属性 `Style`，取值为 `Line`、`Fill` |
| 合计 | 32 个组件集 / 64 个组件 / 每集 2 个变体；页面顶层只有 COMPONENT_SET，没有散落的 COMPONENT |
| 美术 | 每个变体 24 × 24，内容为对应 `icons/ic-<object>-<style>.svg` 导入的矢量；SVG 源文件保持 `currentColor` 不变 |
| 布局 | 页面内 8 列 × 4 行网格，单元 176 × 136，两个变体横向相邻（间距 48） |

## 2. 文件

| 路径 | 作用 |
| --- | --- |
| `figma/library.json` | 组件模型（schema `clawhunt-figma-library/2`）：页面名、命名规则、32 个组件集、每集 `Style=Line`/`Style=Fill` 变体及对应 SVG 文件 |
| `figma/plugin/manifest.json` | 构建插件清单（入口 `figma/plugin/code.js`，`documentAccess: dynamic-page`） |
| `figma/plugin/code.js` | 生成物：在 Figma 内实际建页、导入 SVG、`figma.createComponent`、`figma.combineAsVariants` |
| `figma/verify/manifest.json` | 校验插件清单（入口 `figma/verify/code.js` + `ui.html`） |
| `figma/verify/code.js`、`ui.html` | 生成物：读取当前 Figma 文档，弹出 JSON 报告并一键复制 |
| `tools/figma_templates/` | 上述插件的源模板（`builder.js`、`verify.js`、`verify_ui.html`、`README.md`） |
| `tools/figma_mock.mjs` | 无依赖 Node 校验：把生成后的 `figma/plugin/code.js` 原样放进内存 Figma API mock 执行并断言结构 |
| `tools/figma_evidence.py` | 把交付方回传的真实证据从 `figma-real/` 校验后收进 `evidence/figma/` 并写证据清单；公开版 `run-notes.txt` 在发布副本上脱敏本机路径/用户名/内部工作目录与操作侧标识，原始 `notes.txt` 不修改、不入库 |
| `tools/check_figma_real.py` | 证据校验：校验 `.fig`、PNG、真实校验报告与模型/哈希一致，并校验公开 `run-notes.txt` 的脱敏副本哈希/字节数与泄漏扫描（无证据时 SKIP） |

当前 `evidence/figma/` 已收入真实证据，`check_figma_real` 为 PASS；仅当证据缺失时该脚本才返回 SKIP。

## 3. 交付方在 Figma Desktop 的操作步骤

以下全部在 Figma 桌面版完成（个人免费版即可），不要用脚本伪造任何产物。

### 3.1 建文件、导入并运行构建插件

1. 打开 Figma 桌面版，登录后新建一个空白 Design 文件（例如命名为 `clawhunt-2734-icon-library`）。保持停留在空白页 `Page 1`，不要先放别的内容。
2. 菜单 `Plugins → Development → Import plugin from manifest…`（不同版本可能显示为 `插件 → 开发 → 从 manifest 导入插件…`），选择本仓库的 `figma/plugin/manifest.json`。插件名为 `clawhunt-2734-icon-builder`。
3. 在该空白设计文件中运行 `Plugins → Development → clawhunt-2734-icon-builder`。
4. 预期右下角出现提示：`clawhunt-2734：页面「图标组件」已创建 32 个组件集 / 64 个组件（每个组件集含 Style=Line 与 Style=Fill 两个变体）`，页面被重命名为 `图标组件`，画布上出现 8 × 4 共 32 个紫色组件集，每个含 Line 与 Fill 两个变体。
5. 如插件报错：把右下角红色错误原文记入 `figma-real/notes.txt` 并告知返修子代理，不要手改生成物；若只是重复运行提示，请在全新空白文件中重跑一次。

### 3.2 保存 `.fig` 源文件

1. 保存本地副本：菜单 `File → Save local copy…`（中文界面可能为 `文件 → 保存本地副本…` 或 `保存到计算机`），文件名 `clawhunt-2734-icon-library.fig`，存到 `figma-real/`。
2. 建议关闭该标签后从本地重新打开这份 `.fig`（`File → Open file…` 选择刚保存的 `.fig`），确认页面与组件仍在——这样校验报告读的是已保存的 `.fig` 源文件本身。

### 3.3 运行校验插件并导出 JSON 报告

1. 在已打开（最好是重新打开）的 `.fig` 标签页上，`Plugins → Development → Import plugin from manifest…` 选择 `figma/verify/manifest.json`，插件名为 `clawhunt-2734-icon-verifier`（若已导入过直接运行）。
2. 运行 `Plugins → Development → clawhunt-2734-icon-verifier`，会弹出报告窗口：应显示绿色 `PASS · 文档结构与图标组件库预期一致`，并显示 `组件集 32 / 组件 64`；下方为完整 JSON。
3. 点击 `复制 JSON`，把剪贴板内容原样粘贴保存为 `figma-real/figma-verify-report.json`（UTF-8，不要手工编辑内容）。若复制按钮无效，在文本框内 Ctrl+A、Ctrl+C 手工复制全部内容。

### 3.4 截图（真实屏幕截图，不要拼接或补画）

1. `figma-real/figma-page-overview.png`：页面 `图标组件` 的全页概览，能看到 32 个组件集 / 64 个变体及其名称（可适当放大到能辨认名称；窗口太小时至少保证画布上 32 个组件集均出现）。
2. `figma-real/figma-assets-panel.png`：左侧组件/资源面板（`Assets` / `资源` 标签）展开并列出组件（可搜索 `ic-`），同时画布可见图标组件——这是买方要求的「组件面板截图」。若中文版面板名称不同，以实际界面为准，确保截到的是组件清单面板。
3. `figma-real/figma-variant-detail.png`：选中其中一个组件集（如 `ic-home`），右侧属性面板显示变体属性 `Style`、可取 `Line` / `Fill`，画布上能看清该集的两种变体；可顺带选中变体查看其尺寸为 24 × 24。
4. （可选）`figma-real/figma-builder-success.png`：构建插件运行成功后的提示与画布。

说明：SVG 的 `currentColor` 在导入 Figma 时会被解析为黑色（插件仅在导入的内存串里把它替换为 `#000000`），因此 `.fig` 中的图标为黑色；仓库 `icons/*.svg` 仍是 `currentColor`，未改动。

## 4. 回传给返修子代理（`figma-real/` 目录）

目录：交付工作目录下的 `figma-real/`（与仓库目录 `repo/` 同级，不在 repo 内、不入公开树）。

| 文件 | 必需 | 说明 |
| --- | --- | --- |
| `clawhunt-2734-icon-library.fig` | 是 | Figma 桌面版保存的本地副本原件 |
| `figma-verify-report.json` | 是 | 校验插件复制出的完整 JSON 原文 |
| `figma-page-overview.png` | 是 | 页面全览截图 |
| `figma-assets-panel.png` | 是 | 组件/资源面板截图（买方要求） |
| `figma-variant-detail.png` | 是 | 单个组件集的 Style=Line/Fill 变体细节 |
| `notes.txt` | 建议 | Figma 桌面版版本、实际菜单名称、构建成功提示原文、重开 `.fig` 验证情况、任何异常；回传原件保留不动，入库时由 `tools/figma_evidence.py` 生成脱敏公开副本 `evidence/figma/run-notes.txt`（`evidence.json` 记录公开副本哈希与来源哈希） |

另请用消息回传：`.fig` 与各截图的 SHA-256（由 `Get-FileHash -Algorithm SHA256` 或 `sha256sum` 得到）、文件字节数、实际运行观察（成功提示原文、校验插件 PASS/FAIL、是否重开 `.fig` 后复验）。子代理不会伪造、补画或提前声称已完成。

## 5. 自动检查命令

```bash
python tools/build.py                       # 重新生成 SVG / 总览 / Figma 模型与两个插件（确定性）
node tools/figma_mock.mjs                   # 将生成后的构建插件原样在 Figma API mock 中执行并断言
python tools/run_checks.py                  # 全部校验，日志写入 docs/checks/；当前 6/6 PASS（含 check_figma_real）
python tools/check_figma_real.py            # 直接复核 evidence/figma/ 的 .fig、报告、截图哈希与结构
python tools/figma_evidence.py ingest --from <figma-real 目录>   # 仅维护者拿到新的原始回传目录时重接入：校验、覆盖收入 evidence/figma/ 并写哈希清单
python tools/run_checks.py                  # 重新接入后复跑，check_figma_real 应为 PASS
```

## 6. Mock 能证明与不能证明的边界

- 能证明：生成后的 `figma/plugin/code.js` 可被 JavaScript 引擎执行；在模拟的 Figma API 上会创建/复用 `图标组件` 页、32 个组件集、64 个 24×24 组件、每个组件集含 `Style=Line`/`Style=Fill` 两个带矢量子节点的变体；变体由 `figma.combineAsVariants` 产生；重复运行有防护。
- Mock 不能证明：Figma 桌面版真实 API 的版本差异、SVG 导入的实际渲染、`.fig` 的序列化与截图。这些已由交付方在真实 Figma Desktop 中运行并按第 3–4 节回传，原件收入 `evidence/figma/`，由 `tools/check_figma_real.py` 校验；mock 结果本身不替代这些真实产物。
- 当前真实证据记录的时点：Figma 内校验插件的报告 `generatedAt` 为 2026-12-19T13:08:25.632Z，`.fig` 的 `meta.json` 中 `exported_at` 为 2026-12-19T13:09:48.818Z；记录未包含保存后从磁盘重开 `.fig` 的复验。若需更强保证，可按 3.2 的步骤在 Figma Desktop 重开这份本地副本，再运行校验插件复核。

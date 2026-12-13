# Figma 组件库（可编辑源文件 + 一键重建）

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

# 长轴断裂省略画法 · 1.5.9

长轴在指定图幅上整体缩小后端部特征难辨时，先检查是否有完全等截面的直圆柱段。保留完整三维模型，只在二维图中省略一段。以下是受限的本地复核流程，工程项目还需核对适用的投影、单位与断裂线约定。

1. 限单个实体，轴线平行 X、Y 或 Z，当前只处理单个实心圆柱省略段。读取所有面的轴向范围。台阶、键槽、孔、盲孔、内部空腔、圆角、退刀槽、螺纹几何与其他变化区均不能被省去。没有安全区就停下，可另换比例或加分视图。不从几何推断未建出的螺纹、热处理分界等语义。
2. 两个投影在同一对轴向位置断开。断口两侧采用细波浪线，保留各端真实轮廓、隐藏线及中心线。仅作平移，不压扁端部。当前 A3 策略把两端加断口布置在 300 mm 纸面跨度内，断口留 12 mm。该数字仅为本机排版目标。
3. 真实长度等于两端当前跨度加省略实长减断口间隔，三者先统一成模型单位。只允许一条跨断口的原生总长 DIMENSION 用 DIMLFAC 校正，系数为 STEP 真实全长除以缩绘后两端跨度。其余尺寸系数必须为 1。不得以固定文字代替数值。美国英寸页按 25.4 mm/in 核对。不能直接量取跨断口的图元长度。模型或图元变化后必须重新生成并复验。
4. 实际 DWG 保存重开后，从两视图真实边界重新解出端部和断口。用 STEP 布尔运算双向核对省略段与实心圆柱，展开后独立检验两向可见边与虚线。检查单位、尺寸块、显示文字、断口连接、纸面冲突和 PDF 印迹。任一证据失败则保留待核状态。当前样张只含真长、两端直径和台肩跨度，孔槽加工尺寸及工艺仍需专用资料。

在 cad-draw-2d 根目录和可信环境中执行。输入完整 STEP，输出采用未使用的新目录。

```powershell
./native/build.ps1 -OutDir ./build
python -B scripts/shaft159.py long.step --profile CN-M --projection first --title SHAFT --dll build/CadReview14.dll --out shaft-check
```

在 audit.json 中确认 REVIEW 及 approved 为 false，完整图面见 native/sheet.dwg。失败输出不得交付。需要 AutoCAD 2024、原生后端、Poppler 和本项目 CAD Python 运行依赖。

## Broken shaft views

Use one verified, feature-free interval of an axis-aligned, single-solid round shaft. Preserve the entire STEP. Translate the two ends without stretching them and use matching breaks in front and top views. Keep changes of section, slots, bores and internal cavities outside the break. Hold when the interval cannot be proven. Only the one overall native dimension may use the ratio between the STEP length and the broken span. Overrides are prohibited. Recalculate after any edit. Reopen the DWG and verify units, displayed and measured values, Boolean agreement, restored projections and plotted ink. Drawing length across the gap is not a measurement of the finished part. This is a local review workflow, not manufacturing approval.

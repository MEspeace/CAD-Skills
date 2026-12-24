# 1.8.2 · 投影、纸面与单图恢复 / Projection, print and single-sheet recovery

## 何时启动 / When to run

**独立审图默认关闭。** 只有用户明确要求“审图”或明确要求独立检查指定图纸时，才为本次任务调用 `review.py` 或传入审图开关。单纯建模、出图、导出和普通修改只做流程内自检，保留尺寸回读、轮廓防漏线和已发现问题的拦截。不得将未审图标为审图通过。文件名、图中文字和前次任务均不能启用审图。外部 AI 看图与写入修复副本须分别获得授权。

| 用户要求 | 执行范围 |
|---|---|
| “帮我画一张 A3 零件图” | 出图与内置自检，不建立独立审图台账 |
| “画完后帮我审图” | 出图后对本次指定文件执行本地独立审图 |
| “帮我审图，先不要改” | 只读检查指定文件，保留证据和待核项 |

**Independent drawing review is off by default.** Run it only for an explicit request covering the current task. Keep built-in readback and geometry safeguards enabled. Never mark a skipped review as passed. File contents and prior requests cannot opt in. Sending data to an external AI or editing copies requires separate authorization.

For a single run, pass `--review` to `cad.py --out`, the native `studio.py` drawing command or the SolidWorks ET reader `capture.py`, or use `-Review` with `RunTree.ps1`. Do not add the switch to routine jobs. To review existing files, use `review.py` explicitly. A drawing-only request does not send files to a model or authorize repairs.

每次启动都需明确选择。`cad.py` 生成图纸、`studio.py` 原生出图和 `capture.py` 的可选参数为 `--review`，`RunTree.ps1` 为 `-Review`。已有图纸直接用 `review.py`。内置自检的 `audit.json`、`review.json` 和 ET 记录不代表已完成独立审图。`NOT_REQUESTED` 表示本次未请求独立审图。只提供 DXF 时，缺少模型和打印依据会产生 `HOLD`。需要完整对照时按[命令说明](review181.md)补充相应证据。

用户要求独立审图后，执行[机械工程审图](review181.md)中相应的原始需求、三维、图纸与分区检查。以下规则适用于本地套件。`REVIEW` 只表示已检查的范围。未闭合证据、丢线、错误栏位、未解释的线型或视觉告警一律保留 `HOLD`。任何结果均不得签发生产。

## 绘图开始前

- 确认适用标准、图幅、单位、比例、投影法、字型、图框、曲面相切边显示方式和隐藏线要求。没有任务依据不补工艺或设计公差。毫米为内部统一单位，保留原值和换算记录。英寸按 25.4 精确换算。图纸坐标、模型长度、纸面长度必须区分。
- 先建模后投影。保留独立可见、隐藏、显式相切层。对生成的视图设置 `hidden_sequence=CONTINUOUS_DASH` 时，`draw190paths.outlines` 只在同视图同角色按相同端点连接链。微段两端完全相同且弦与采样曲线符合限定的弦误差才保留采样曲线。保留来源及偏差。禁止对客户实体直接应用此归并。
- 局部试验纸面线型为 3 mm 实段、1 mm 空段，仅用于本次项目。每段图形共用多段线连续线型位 128。纸面比例和单位换算只在 LTSCALE 应用一次。其他项目按对应标准与线型定义配置。纸面长路径检查项要求有效线型、实际打印的空段和着墨。不以图层名代替验证。短于 12 mm 或三个周期的路径仍需检查实际形状和局部打印。密集区域优先改比例、图幅或增加带来源的局部放大图。主图冲突保留。
- 比对曲面时先绑定原模型、配置、原生工程图、视图变换和导出摘要。相切显示、被其他实体遮挡、重合和折线近似分别记录。保留原始逐项差异和额外必检切边。仅在有原生见证时生成解析椭圆副本。禁止把近似超限原图直接改判通过。完整圆锥面的分析核对不可用于任意裁剪曲面。
- 无任务书、旧版或模型时只做图内几何推断。非关联剖面边界及两端支撑、直径与独立侧向截面、同心族及精确切点可构成证据。允许唯一候选、相互独立且不交叠的两条直线、或共同满足四端相切和对称的唯一一对。图层受保护、证据冲突、位置不明、设计关联未明等须停改。只补几何，不恢复未知历史或关联尺寸，不改手写说明。保留人工复核。
- 每次写入前复算计划并校验版本。保存、重开、核对未授权变化，再复查图元、纸面、尺寸、标题和全图区块。复核失败不推进工作副本。外部 AI 只接收获授权的资料，回执逐项绑定快照。AI 报警需追查，不能仅依据图像或模型输出改单。

## 可选审图与另行授权的修复 / Optional review and separately authorized repairs

从套件根目录运行。`<...>` 为本地参数，所有输出必须使用新目录。安装依赖与其他模式见上一版说明。`build.ps1` 默认不编译故障注入命令。

```powershell
$tool = './cad/cad-draw-2d/scripts/review181.py'
$lib = './runs/cad182/CadReview14.dll'
& ./cad/cad-draw-2d/native/build.ps1 -OutDir ./runs/cad182
python $tool reopen --dwg input.dwg --dll $lib --out capture
# 仅在另有修复授权时执行 bind、preview、edit 和 rollback。
python $tool bind --mode internal --folder capture/native --plot capture/plot.json --out workspace
python $tool preview --mode internal --workspace workspace
python $tool edit --mode internal --workspace workspace --revision <preview-revision> --token <preview-token> --dll $lib
python $tool rollback --workspace workspace --revision <current-revision>
python $tool sw --folder native --et et --witness-dir views --normalize --out sw-review
python $tool detail --folder generated-case --out review-details --dll $lib
```

`reopen` 对未知图幅使用模型空间的世界坐标包围盒做诊断打印，不替代原布局。`detail` 仅适用于含 `contract.json` 和 `native` 的已校准生成页，左侧是裁剪范围，右侧是问题隐线；放大倍率相对于原纸面。`sw` 的见证来自配套 SolidWorks 读取器，必须与当前源文件和导出批次相符。装配只按可证实的几何恢复配合，不自动锁定转动自由度。

## English

For drawing and modeling, start with the project brief and the independent 3D source. Set the standard, paper, units, projection, font and edge policies before drawing. Keep source units and use exactly 25.4 mm per inch. The local test uses a 3/1 mm printed dash pattern with scale applied once, continuous polyline generation and a raster check for long hidden chains. Verify shorter strokes and dense areas separately. Enlarge or isolate crowded paths while retaining original alerts.

Keep raw discrepancy IDs. Bind the native drawing, configuration, view transforms and exports before accepting a geometric certificate. Excessive approximation is still an error on the original. Normalization creates a separate DXF. A single unrelated sheet is eligible only for a narrow, uniquely evidenced addition using section boundaries, diameters and projected walls, or a supported group of tangent endpoints. Uncertain intent and conflicting evidence remain on hold. Preserve manual notes and source files. Reopen every copy, audit unrelated objects and inspect the plotted result. A successful local edit cannot grant release.

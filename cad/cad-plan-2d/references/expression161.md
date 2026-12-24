# 1.6.1 本地机械制图 · 先选表达，再排尺寸

适用七个机械配置，A3 横幅，原生 DWG 需 AutoCAD 2024、项目 Python 依赖和 pdftoppm。先确认项目版次、单位、第一角或第三角、用途和实际打印幅面。沿用项目标准卡。下列数字属于本项目的可读性筛查参数，不能当成标准条文或制造批准。

## 出图动作

1. 将输入标成文字新建、模型出图、按旧图复核。受控板件描述见[文字入口](brief161.md)。单张残图没有模型时不得伪造原生参照或认定遮挡区内容。
2. 从 STEP 取得完整投影、切位、中心线、原面及特征登记，保存重开验证为 `NATIVE_REVIEW`。保留[全量加工附页](production160.md)及原始模型。紧凑图是带主要定位尺寸的阅读套图，不得用来取代工艺附页。多实体只给组件外形和切面，不把不同件的孔串成一条尺寸链。
3. 判断是否缺方向、缺内部信息或打印后无法分辨。三个视图仍保留，按下表选附图。普通和带剖视两种布局分别计算可用比例。所有图页的模型空间均用真实长度。以项目指定输出幅面检查，缩印时重新评估。
4. 先按[尺寸链](chain161.md)锁定功能和基准，再排尺寸。已知基准优先共基准，节距有要求时用连续式，配合、定位孔距等必须直标的跨距先保留。位置图只处理同一轴上的定位关系。孔径、深度、形位及表面要求另核[批准依据](requirements161.md)。
5. 逐页回读 DWG 和打印 PDF。核轮廓、隐藏线、中心线、切位、材料岛、索引及其落点、两端见证点、尺寸块显示和文本包围框。遇到证据不足、文字碰线、真实尺寸不符或覆盖不完整时保留 HOLD，不能以删线、删尺寸、修改显示值或放宽误差消除警报。

| 观察到的问题 | 表达选择 | 复核要求 |
|---|---|---|
| 外形已清晰，尺寸和说明能解决问题 | 不补图 | 不因有空位而凑局部图 |
| 只需看一张局部平面 | 指明 STEP 面号，单列该面边界图 | 限单件平面，不能据此断言邻件可见性 |
| 斜面被缩短，需要真形 | 沿面法线单列辅助面图 | 标出 N、U、V 和面号，用 STEP 另一套曲线采样复算。无法定位时停绘 |
| 内部集中、外形仍重要 | 有单一切深、近侧实体和材料证据时用局部剖，必要时放大 | 波浪线两边分别核外形和材料。无安全开口时退回已核整剖 |
| 隐藏轮廓分散在多处 | 完整阶梯剖 A-A | 主图保留剖切路径和箭头，核对每条切位及材料岛 |
| 可见细节过密 | 在母图标 B 或 B、C，次页原尺度几何分别打印 | 核对父图位置、增益和另一套裁剪结果，裁剪边不能作尺寸基准 |
| 薄边难读、整幅过长 | 优先整幅放大。放不下则连续分段，接缝重叠 8 mm 纸面 | 每段并集须覆盖原投影。只有可证等截面长轴才按[断裂规则](shaft159.md)省略 |

### 当前自动决策范围

`express161.py` 对俯视方向按宽度四等分，统计隐藏线实长。总长与宽高和之比大于 0.45 且有有效分区时寻找局部开口。大于 1.24 且至少三个有效分区时保留完整阶梯剖。有效分区长度须大于 0.29 倍高度且纸面超过 2 mm。起始切位来自已核底稿。集中情形无可信开口则用已核整剖。指定 `section=true` 可强制保留整剖。

普通外形放大以投影窗的加权线长、独立线条和纸面尺度估计疏密。默认估算间距目标 1.15 mm，可用 `detail_pitch_mm` 在 0.25 至 5 间调整。只在同一母图选择至多两个分开的窗口。候选窗数不等于必须表达的特征数。该估算不能证明所有细小特征都已解释。三视图短边小于 12 mm 时加独立阅读附页，放大后短边目标至少 17.5 mm。单个小倒角可由有依据的引线明确时不必为此专设放大图，程序不会从自由文字自动证明这种等效性。

`x`、`y` 均从正视局部最小端起计，单位固定 mm，美国配置只在 CAD 输出端换算。主图自动排入外廓和可核实的正对孔心，每轴默认最多四个位置。未排位置列入 `deferred_stations` 并回查完整坐标附页。指定位置要包含两外端，两端和中间站均应有证据。显式功能约束冲突、见证点不存在、跨度过窄或超过三层则停止，禁止悄悄省略。公差累计与参考边由 `chain161` 单独处理，紧凑图不会把它们当普通控制尺寸。无依据时 `REVIEW` 只表示名义排版可供复核。

## 命令

从 cad-draw-2d 目录执行。使用新的路径。按 [1.6.0](production160.md) 生成 review160。已核单件有登记时传入 --register，多实体去掉。无 --dll 只生成 DXF 预检。可选 --options 路径使用下方 JSON。仅需某一面的真形时，按原模型和批准的 STEP 面号单独运行 plane161。任意斜向剖和无面号的自动视向推断不在该命令范围。

```powershell
python -B scripts/draft161.py part.step review160/master compact --register review160/sizes/1/machining159.json --dll build/CadReview14.dll
python -B scripts/plane161.py part.step review160/master face-review --face 82 --dll build/CadReview14.dll
```

NVU320 的仿真输入。要求 47.15 和 78.50 两中心直标 31.35，保留总长 84.50，余下 6 由链得出。仿真不能用于生产。

```json
{"x":{"at_mm":[0,47.15,78.5,84.5],"policy":{"datum":0,"mode":"baseline","functional":[[1,2]],"evidence":"SIMULATION / span"}}}
```

## English · selection and checks

Start from a verified STEP master. Keep the full feature registers. Preserve aligned orthographic projections at true model size. Compare paper scales with and without a stepped section. A missing direction calls for a separate view. A visible but crowded contour may need enlargement. An isolated interior requires a supported local cut. A dispersed interior or an unsafe break calls for a verified full cut. Do not invent a datum, manufacturing intent, hidden feature or process value. These paper limits are project heuristics.

Use the commands above for the compact set and an explicitly identified planar face. The latter shows that face alone in its local frame. It cannot resolve surrounding occlusion. The compact solver selects zero to two windows on one parent, and adds whole or overlapping reading sheets when needed. Revalidate after any print-size change. It does not guarantee complete machining annotation.

The optional JSON policy uses mm offsets from front-view minima, even for inch drawings. Include both extrema. Explicit direct spans are mandatory. Keep tolerances and reference links in the separate [chain check](chain161.md). Inspect deferred stations against the complete register. Confirm [design authority](requirements161.md) separately. Check native readbacks against the verified master and STEP, including path multiplicity, clipping, hatches, leaders, true dimension endpoints and printed ink. A REVIEW outcome never approves production.

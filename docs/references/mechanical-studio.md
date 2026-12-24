# 机械任务 / Mechanical tasks · 分项规则与版本沿革

原入口的详细条目依原顺序保留。按当前任务读取对应段落，命令以原技能根目录为起点。

The original rules follow in order. Select the applicable section and run relative commands from the skill root.

## 输入与复审 / Input and review

### 机械建模与制图工作流

先分清任务是从零设计、已有模型出图，还是旧图反建。按输入选择技能，保留任务书、模型和图纸的独立依据。

Choose a route from the available brief, model and drawing, and verify each output at its source.

**[投影与单图恢复 / Review and recovery](../../cad/cad-draw-2d/references/review182.md)**

统一核对模型、图纸及原始依据。

**默认执行程序校核和 AI 独立复审。人工复核默认关闭。** 出图后检查尺寸、轮廓和打印效果。读取 `visual.json`，先独立查看每个图块和尺寸，再用 `review.py respond` 核对回执。已有本版完整 AI 回执时直接核验。缺少回执标 `PENDING`，保留程序发现的疑点。用户要求人工复核时才附清单。原件只读，外传图纸和写入修复副本分别取得授权。

**Run program checks and independent AI review by default.** Inspect every item in `visual.json` and reconcile the answers. Request a human checklist only when the user asks. Keep originals read-only and get separate authorization for external transfers and repairs.

## 尺寸、剖视与排版 / Dimensions, sections and layout

### 机械建模、制图与独立校核

先按[原面清单](../../cad/cad-draw-2d/references/coverage163.md)核查遗漏，再按[斜向特征](../../cad/cad-draw-2d/references/inclined163.md)及[斜槽和凸台](../../cad/cad-draw-2d/references/shape163.md)选择表达。只按明确任务要求处理工艺信息，不自行制定加工路线。原生图和实际打印页均须复验。

多向内孔和槽端按[孔位页](../../cad/cad-draw-2d/references/bore162.md)安排可核对的尺寸，依[跨视图归属](../../cad/cad-draw-2d/references/ownership162.md)排除重标。有可信工艺卡时按[工序分配](../../cad/cad-draw-2d/references/process162.md)核余量和验收依据。

先按 [1.6.1 机械表达](../../cad/cad-draw-2d/references/expression161.md)判断局部视图、剖切和放大需求，再选[尺寸链](../../cad/cad-draw-2d/references/chain161.md)。[板件文字输入](../../cad/cad-draw-2d/references/brief161.md)和[制造要求](../../cad/cad-draw-2d/references/requirements161.md)分别校核，不能由几何推断设计依据。

加工特征附页使用[1.6.0 加工几何与独立核查](../../cad/cad-draw-2d/references/production160.md)。原 693 面见[逐面追溯](../../reports/dim-1.6.0.md)。相切线缺失见[恢复规则](../../cad/cad-draw-2d/references/gap160.md)。陌生同轴装配的原生配合与剖面线见[SW 1.6.0](../../reports/sw-1.6.0.md)。

先判断是否适用 [1.5.9 联合排版](../../cad/cad-draw-2d/references/multi159.md)、[单件加工证据](../../cad/cad-draw-2d/references/size159.md)或[等径长轴断裂](../../cad/cad-draw-2d/references/shaft159.md)。SolidWorks 原生局部剖视及指定机构联动见 [SW 1.5.9](../../sw/v159/README.md)。

单区域流程可用 [CAD 1.5.8 局部表达](../../cad/cad-draw-2d/references/local158.md)，规划 B 索引、局部剖切、尺寸和分视图。需要原生工程图关联时用 [SW 1.5.8](../../sw/v158/README.md)。图源和原生引用各自验证。

出图前先规划[纸面可读性](../../cad/cad-draw-2d/references/readability157.md)。保存重开后分别报告几何一致性与可读性，保留总图和放大页。

## 建模、出图与验收 / Modeling, drawing and acceptance

1. **阶梯剖与多实体机械审图**　读取 [1.5.7 切位规则](../../cad/cad-draw-2d/references/offset157.md)、[执行说明](../../cad/cad-draw-2d/references/run157.md)和选定的地区卡。先保留源 STEP 摘要、独立切线及投影依据，再按保留体遮挡出图。从原生实体、回读和实际打印核对方向、底层尺寸与显示。不得以图面内部一致判为设计通过。
2. **陌生 STEP 原生重建与联动**　按 [SW 1.5.7](../../sw/v157/README.md) 先验证等截面证据，再重建、保存、触发、核对和回退。无法验证原生特征关系时报告待核，拒绝把导入体当作可编辑特征历史。
3. **其他既有工作流**　先确认原始模型、单位、基准、投影法、图号和批准版次。依据 [CAD 规划入口](../../cad/cad-plan-2d/SKILL.md) 读取对应地区卡和[独立验收规则](../../cad/cad-draw-2d/references/review156.md)。全剖须含保留实体中未被遮挡的边，剖面填充和可见线分别校核。原图、原模型、用户会话保持不变。

- **已有单实体 STEP**　按[机械出图](../../cad/cad-draw-2d/references/run156.md)使用 draft156，再从 STEP 与重开证据独立复核。主视方向正交，箭头向下的 A-A 保留后半实体。首次使用陌生件时核查主视与剖切选择是否符合设计用途。只按绘图计划比对不得判定几何正确。
- **从零创建**　按[字段契约](../INPUT.md)转写明确要求，四类原生模板可用 Studio.ps1 的 plan、build、verify。单件主图同样走完整剖视和尺寸复核。该入口附带四视图 SLDDRW。若还要求 SW 原生关联尺寸、全剖和改参批量验证，另走[原生五视图路径](../../sw/v156/README.md)，本轮覆盖七组受控设计。注意更换孔距后重新求剖切线，不能假定原生引用自动迁移。
- **只有二维图纸**　先核对尺寸链、剖切箭头、投影和图面证据。只在可唯一确定已支持结构时重建。不清楚的材料、配合、公差及结构不得采用示例值。
- **验收**　新输出目录中复验实际 DWG、DXF、打印印迹、原生尺寸及源 STEP 独立几何。检查显示值、孔轴关系及英制换算。遇缺证据或冲突保留 HOLD。旧版图样不因曾经通过回读而免验。不得自动签发或发布。

[当前情况](../../CURRENT.md) · [复验与限制](../../reports/1.5.6.md) · [操作说明](../../README.md)

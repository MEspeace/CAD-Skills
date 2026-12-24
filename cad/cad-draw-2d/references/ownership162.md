# 1.6.2 跨视图与跨页重标 / Dimension ownership

适用于同一设计版本的一套机械图，覆盖 CN-M、ISO-M、EN-M、DE-M、UK-M、US-M、JP-M。先按[单轴尺寸链](chain161.md)检查定位覆盖、功能跨距和闭环，再核对不同视图、页次中的重复标注。该步骤只处理直线尺寸。直径、半径、角度、形位公差、表格数据与文字要求须另行校核。

## 证据与输入

- 先核定模型、图号、版次、配置和图纸集合。设计替代方案分组检查。单条尺寸的标识 `id` 在本组内唯一，可由页号与原生句柄组成。记录 `page`、`view`、实体实例 `body`、特征或特征对 `feature`、语义角色 `role`、加工阶段 `stage`。组合件中的不同实例必须分开。特征不能仅用“孔”或“轮廓”代替。基准式和连续式属于排版，当控制同一定位要求时保持相同语义角色。
- `axis` 取全局 X、Y、Z、-X、-Y、-Z 或三分量单位向量。`a,b` 是两个模型端点分别在该轴上的带符号投影，`mm` 是未舍入的正长度。按投影方向反转时，两坐标都取负。所有长度在核实单位后统一换算成毫米。英寸乘 25.4 一次。不能直接使用图纸坐标、纸面比例或尺寸显示文本。
- 优先传入 `revision`，例如同一源模型摘要。新旧混用或仅部分记录有版本会暂停。全部不传仅适用于上游已独立确认单一来源的集合。提供 `faces=[起点ID,终点ID]` 可拦截同一对定位要素变位。提供 `anchors` 两个世界坐标三维点可发现相同投影但实际横向错位。两者均按输入 a、b 顺序。依据不足时保留待核，不凭等值推断同一特征。
- `priority` 数字越小越优先，默认 0。应先由设计指定及可读性决定。相同优先级按页、视图、标识排序。`qualifier` 可记录配合、数量、基准方向及附带要求统一编码，避免删除唯一依据。只要含有未转录的独有附注，不准自动删改。
- 两种偏差输入二选一。`minus,plus` 为非负幅值，`lower,upper` 为带符号偏差，均用毫米。反向投影不改变该正长度的上下偏差。缺失公差与显式零公差不同。`reference=True` 单列参考尺寸，不承担定位，不接受附带公差。无直接控制项的参考会列入 `reference_only`，须另核派生链与标志。
- 长度一致性采用 0.000001 mm 与跨度千分之一的较小值。两次观测端点允许 0.000001 mm 数值噪声，轴向量允许差 1e-10。十倍范围内的模糊匹配一律暂停。以上仅用于数值识别，不能作为设计公差。若只有标量位置且没有稳定要素对，明显移位的两个区间可能属于不同标注，必须与原模型应有项对照。

## 使用 / API

```python
from ownership162 import plan, check

main = dict(id="P1:D1", page=1, view="front", revision="R4", body="part-1",
            feature="F3|F8", faces=["F3", "F8"], role="linear", stage="nominal",
            axis="X", a=10, b=50, mm=40)
other = dict(main, id="P2:D2", page=2, view="side", axis="-X", a=-10, b=-50)
candidates = [main, other]
decision = plan(candidates)
# With actual reopened evidence collected separately:
# audit = check(measured_rows, expected=candidates)
```

在 `cad-draw-2d/scripts` 使用。示例的第二条在页间重复。`keep` 为保留控制项，`suppress` 为建议不重复绘制的项目，`owners` 从重复项指向选定项，`references` 单独保留。程序不删除图元。出现相互冲突的偏差、端点、附件或同视图重复参考时整组 HOLD，禁止使用部分结论。

保存并重开后，用实际 DIMENSION、测值、界线落点、参考标记、文字覆盖及单位重建 `measured_rows`。隐藏、脱离关联、文字改写分别用 `hidden`、`detached`、`override` 布尔值报告。核查器独立两两比对并重建保留项，不读取去重建议。传入完整去重前期望集合时可查缺失、换页、移位和身份改变。只调用 `check(rows)` 不能证明完整性。核查失败抛出 ValueError。REVIEW 始终需要复核。

## English operating notes

Use one verified revision and one design variant per register. Identify a body occurrence, feature pair, semantic role and manufacturing stage independently of sheet and layout. Equal lengths alone are insufficient. Use global unit directions and signed scalar model projections a and b in millimetres. Negate both coordinates when the axis reverses. Keep tolerances on the positive length unchanged. Optional face IDs and 3D anchors follow input endpoint order. Named endpoints detect shifts. Supply signed lower and upper deviations or nonnegative minus and plus magnitudes, never both. Keep unique notes in qualifier and verify any attachments before suppressing a repeated driving dimension.

Lower integer priority wins, then sheet, view and ID. A contradictory group gives HOLD and no printable subset. Keep references separate and justify orphan references through an independent chain. A plan never edits CAD files. After saving and reopening, reconstruct observed rows from the actual entities, including visible text, units, witness points and flags. Compare them to the original unsuppressed candidate set with check. The auditor reranks the candidates independently. Without an expected set it cannot detect omissions. Numerical matching uses 1e-6 mm and an axis distance of 1e-10 with an ambiguity band up to ten times these values. These are computational thresholds only. Run separate checks for closed chains, non-linear dimensions, hidden geometry, tables, physical fit and process authority.

# 1.6.1 单轴尺寸链与功能跨距 / Linear dimension chains

适用于 CN-M、ISO-M、EN-M、DE-M、UK-M、US-M、JP-M。先按[原面追溯](size160.md)核实输入。每次仅处理一个视图、一个方向、一组相同来源和版次的名义位置。坐标与偏差以毫米输入。英寸按 25.4 mm 换算一次，纸面比例、显示精度与原始模型数值分开处理。坐标可为负，先核准原点并严格递增排序。不要为了匹配基准凭空插入位置。

## 选用与停改

1. 在 `cad-draw-2d/scripts` 调用 `chain161.propose(stations, policy=None)`。默认只提议名义位置的排版。至少四个位置且最大和最小间距之差不超过 0.000001 mm 时优先连续式。至少四个位置且最大间距超过最小间距四倍时优先混合式。其余优先共用基准。上述阈值仅用于布局，不能认定设计意图。
2. 已指定基准时自动模式优先从此处标注。无基准依据时，以直接控制尺寸出现最多的端点作为候选，平票取较小索引。没有控制尺寸时选首个位置。已提供依据的直接跨距先于布局。混合式可连接相邻的小间距。参考尺寸占用某个跨距时允许改用其他连接，须检查 `advisories`。
3. 位置索引从 0 开始，所有跨距满足 `i < j`。每组 n 个位置恰需 n−1 条相连、无闭环的定位尺寸。参考尺寸单列，不参与定位，不得重复控制尺寸。图面须按适用规则区分参考尺寸。缺基准、强制闭环、重复定义、参考与控制冲突、无可用连接、缺少目标所需公差或极值超限均返回 `HOLD`，不绘制失败链。图上没有依据的数值不补零。
4. `REVIEW` 仅表示可复核，`approved` 恒为 false。分别记录 `datum_basis`、`missing_tolerances`、`tolerance_stacks`。无目标且公差缺失时仅保留名义尺寸。明确的零宽公差保留并提示复核。对装配配合、加工顺序、基准要素、形位公差或多轴相关误差另行取证。
5. 用 `chain161check.check_plan(stations, proposal, policy)` 独立审核方案。实际出图须在保存、重开后，用原模型另取的位置和实测标注调用 `chain161check.check(stations, edges, policy, references)`。从界线落点映射位置，用实际测量值填 `mm`，检查箭头、可见性、精度、文字替换、参考标志、公差与跨页重复。不得以计划尺寸充当回读。未实现相应标记或偏差回读的出图端应暂停相应策略。

## 接口与受控算例 / API and artificial fixture

```python
from chain161 import propose
from chain161check import check_plan
stations = [0, 20, 50]
policy = dict(
    mode="auto", datum_mm=0, evidence="Synthetic only",
    functional=[[0, 1], [0, 2]], references=[[1, 2]],
    tolerances=[dict(i=0, j=1, minus=0, plus=.10),
                dict(i=0, j=2, minus=.02, plus=.05)],
    limits=[dict(i=1, j=2, minus=.12, plus=.05)]
)
proposal = propose(stations, policy)
if proposal["status"] == "REVIEW":
    audit = check_plan(stations, proposal, policy)
```

- `mode` 可取 `auto`、`baseline`、`chain`、`hybrid`。输出 `mode` 为实际布局，`preferred` 为原偏好。基准用索引 `datum` 或按输入坐标系的绝对位置 `datum_mm`。同时提供时须指向同一点。除布局偏好外，所有设计约束均需非空 `evidence`，调用方须独立核对图号、版次及批准状态。
- `functional` 强制直标。`tolerances` 也强制直标。`references` 只供参考。`limits` 检验推导跨距，不强制增加尺寸。偏差 `minus`、`plus` 均为非负毫米幅值，只支持包含名义值的区间。相反方向的段须互换上下偏差。例中 BC = AC − AB，极限为 49.980 − 20.100 至 50.050 − 20.000，即 29.880 至 30.050 mm。若下限要求 29.950 mm，则差 0.070 mm，停改。
- `edges` 各条包含 `i,j,mm,role`，角色为 `baseline`、`chain`、`functional` 或 `bridge`。参考尺寸使用 `role="reference"`。独立核查器使用有理数和断边后两侧的位置归属求符号。算法按最坏极限相加，不做统计分布、热变形或空间公差预测。

## English operating notes

Use one view, one axis and a single source revision. Supply strictly ascending coordinates in millimetres. Convert inch values once with 25.4 mm per inch. Keep paper scale and rounded display text separate from model values. The API above uses zero-based endpoints with i < j. Use an index for datum or an exact coordinate for datum_mm. Both must agree when present. Never add a fictitious origin. Independently verify the approval and revision of every design constraint.

Auto prefers the specified datum, otherwise a chain for four or more uniformly spaced stations within a 0.000001 mm gap spread, a mixed layout for four or more stations with a gap ratio over four, and a baseline otherwise. Geometry suggests a layout only. Without an explicit origin the most frequent mandatory endpoint is a candidate, with the first station as fallback. Functional and toleranced spans must be direct. References cannot locate a station. Limits evaluate derived spans without adding a driving dimension. Supply nonnegative lower and upper deviation magnitudes enclosing nominal. Reverse traversal exchanges them. Use worst-case arithmetic for independent one-dimensional intervals only.

HOLD prevents output of a failed chain. REVIEW still requires approval. Missing bounds remain unknown. Zero-width intervals trigger review. Run check_plan on the candidate, then check independently measured dimensions after saving and reopening the drawing. Match extension origins, visible measurements, units, tolerance fields, reference markings and text overrides. Use n−1 connected driving spans without a cycle. Do not substitute a proposed edge list for measured evidence. If the drawing backend cannot verify a required annotation, hold that operation. Check other views, duplicated dimensions across sheets, geometric tolerances and assembly effects separately.

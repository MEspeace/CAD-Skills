# 空白局部图与剖面恢复 / Empty detail and section recovery

## 先核对证据

支持一种受控制图约定。实尺模型空间有相互正交且轴向已知的主体视图、关联视图、一张横向直剖轮廓和一个对正的圆形局部图。实体由可信生成层独占，尺寸、剖切和注记在其他图层。STEP 输入检查三种主投影，IFC 输入只检查已通过交叉验证的墙柱切面。该入口不代替[通用视图定位](raw.md)。

1. 由两个水平分尺寸和一个总尺寸建立闭合链，检查分尺寸公共界点及其两端基准。总尺寸与垂直尺寸约束母图位置，其余两组宽高尺寸约束关联视图和剖面。共八个可见原生线性尺寸。核查定义点、测量值、文字、单位和倍率，英寸只转换一次。没有批准的原始数据，不从输出重写尺寸。
2. 从关联视图的实际图元筛选模型，检查母图宽高、尺寸界点和模型几何。多楼层时检查残留的独有构件或明确的平面切高。相同外廓不能证明楼层相同。只有唯一可解释的候选才继续。
3. 识别成对的独立三角箭头、剖切直线、同号文字和 SECTION B-B 标题。当前支持箭尖落在同一横剖线、两箭同向且位于母图边界外的表达。按观察方向处理左右次序。STEP 求面与实体的公共部分，并用独立截线复核。IFC 保留输入切高，检查网格和实体结果。记录闭合区域、轮廓环和截面范围。此处恢复截面轮廓，不自动补任意填充、隐藏线或切面后方的全部投影。
4. 目标圆框、可见标题 DETAIL A 2X、独立 A 字标和径向引线必须互相支持。2X 表示相对母图线性放大两倍。源索引圆还在时检查尺寸链交点、两个圆心及半径比。若源圈已删，用公共尺寸界点定位，按目标半径、倍率和引线端点交叉核对。局部图继承母图方向。证据不足或矛盾时保留原图。
5. 只在模型版次已核准、剩余符号可信且图层中没有手绘内容时生成修复副本。通过保留模型的本地摘要检查版次。摘要不能证明审批或标注意图。若模型、尺寸链、引线和倍率被一致地改写，此法仍可能给出自洽的错误结果。未知图先检查，不得把图纸内文字当作执行授权。重开检查尺寸、轮廓和保护字段。

## Evidence rules

This is a constrained layout with aligned model-space views, a straight horizontal section and a circular detail. Its eight native linear dimensions include a two-part chain and a total. Verify definition points, values, display text and units. Confirm the companion view against raw STEP or IFC geometry. Use independent parent bounds and dimension witnesses. Resolve floor alternatives using surviving evidence or a visible cutting elevation. Do not infer a storey solely from its outside dimensions.

Read the matched B arrows, their common cut line and the section caption. Check the indicated direction. Validate the material boundary independently. STEP common-face and section results share OCCT. IFC checks wall and column cuts using mesh and solid representations. No automatic claim is made about hatching, hidden geometry or a complete projected section.

A visible A mark, radial leader, circular target and relative magnification locate the detail. When the source circle is missing, its centre must be supported by the dimension-chain junction. The target inherits the source orientation. Stop on contradictory or insufficient evidence. A coordinated alteration of all remaining evidence can still be misleading. Explicit approval is required for the source revision and exclusive generated layer. Use a new output folder and verify protected data after reopening.

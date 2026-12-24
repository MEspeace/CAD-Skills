# 从原始模型定位陌生图纸 / Match from raw models

先确认候选 STEP、IFC 来源和项目版次、物理单位、模型空间、生成层所有权。只读检查不要求预建视图库。没有原始模型或独立矢量依据时，报告未核范围，不凭图纸自身补出设计意图。

1. 从原始模型即时求解。STEP 使用 XY、XZ、YZ 正投影视图，双路径离散可见边。IFC 取接近零标高的至多六个不同楼层高程加 1200 mm，另取首个有效墙柱水平轮廓包围框的 X、Y 中剖面。核对墙柱交线的网格与实体结果，记录不可用的求解结果。这些候选不是项目规定的默认切高。读图确认切高覆盖范围。
2. 在同一几何图层检索多视图，按弦向、长度、平移和方向投票。正投影在模型空间按实尺匹配。允许连续的二维平面旋转。圆形局部边界应独立成层，局部视图另求旋转、平移与等比缩放。可处理视图乱序、图元交错和相交。不要将任意三维视角、未知非等比缩放、复杂布局视口、视图裁断或详图形状无限外推。
3. 检验实体对应、特征分布、位姿拟合误差和近似对称解。几何近似与重复计数分开。不能确定哪组线受哪个视图控制时，保留候选和证据。镜像、版次冲突、大范围无证据、未定位的局部框、未知线群、受保护对象或部分重合均应先查。
4. 仅在来源明确获准、整层均由程序独占、所有候选视图有依据且用户同意时修复副本。图层名本身不能证明归属。无错对照与答案仅在匹配结束后验收。重开后再次定位、核查保护字段及尺寸。程序不能证明故意删改、局部特殊表达或设计意图。HOLD 时不签发，不采用任何中间候选文件。

## English

Check the source revisions, units, model space and layer ownership. On-demand matching needs raw STEP or IFC files. It needs no saved library. Without independent evidence, report unverified areas.

The implementation tries three principal orthographic STEP views. It proposes IFC wall and column cuts at up to six storey elevations nearest zero plus 1200 mm, and two middle sections based on the first usable horizontal extent. Confirm the intended cut independently. The STEP methods share the HLR engine. IFC mesh and solid paths share an IFC loader. This is scoped evidence, not independent verification of design intent.

It uses chord correspondences to vote for translations and continuous in-plane rotations in a shared layer. Full views use real model-space size. A circular detail rim on a separate layer allows independent rotation and uniform magnification. Other arbitrary viewpoints, layouts, irregular crops or anisotropic scales are not assured. Separate geometric coincidence from multiplicity. Inspect partial hypotheses, competing placements, reflections, ambiguous circles and unexplained content. Never infer ownership from a layer name or draw a missing detail when its scope is unknown. Repair only approved generated geometry on a new copy. Recheck associations and protected data after reopening. HOLD blocks delivery.

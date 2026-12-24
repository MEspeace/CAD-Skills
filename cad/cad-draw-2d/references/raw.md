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

## 命令 / Commands

按 [三维参照安装说明](repair.md) 准备 Python 环境。原始模型目录只放当前项目可信的 .step、.stp 或 .ifc。无需复制任何清单、剖切参数或正确图。每次新建输出目录。库只在本次进程中计算。

Use the [3D setup](repair.md). The model folder should contain trusted .step, .stp or .ifc files relevant to the project. All reference geometry is built in memory during the run. Use a new output directory each time.

~~~powershell
$py = '.\.venv\Scripts\python.exe'
$s = '.\cad-draw-2d\scripts'
& $py "$s/raw_review.py" models received.dxf --out scan --workers 3
& $py "$s/raw_review.py" models received.dxf --out proposal --workers 3 --model-authoritative-layer L577
& $py "$s/raw_review.py" models received.dwg --out native --workers 3 --plot-factor 1 --model-authoritative-layer L577
~~~

默认只读。--model-authoritative-layer 仅用于已经批准按模型修复的独占层，程序完成几何检索后再检查名称。删除、平移和补线可能对应真实设计变更。没有可靠版次不得授权。源模型必须与任务使用的尺寸语义一致。原生桥仅限可信简单图、Windows 和 AutoCAD 2024。--plot-factor 是纸面每毫米对应的图形单位数，只用于打印。输出以 summary.json、sources.json 和 sheet/review.json 为准。

退出 2 表示评审结果，1 表示拦截或错误。MATCHED_SCOPE 只涵盖给定范围，REPAIRED_REVIEW 是修复待复核。tentative_views 和 tentative_only 标记局部推测，禁止直接执行。无法核实的空白区域不写入。多段线恢复维持采样精度，原生曲线同版复原见[矢量参照](unlinked.md)。

Read-only by default. The optional authority argument confirms an exclusive generated layer only after matching. Do not provide it unless the revision and intended changes have been approved. Use the native bridge with supported simple drawings on Windows and AutoCAD 2024. Plot factor is drawing units per paper millimetre. Inspect summary.json, sources.json and sheet/review.json. Exit 2 indicates a review result and 1 a hold or error. Partial hypotheses are diagnostic only. Never use an intermediate file from a rejected run. For native curve restoration from an approved vector source see [vector evidence](unlinked.md).

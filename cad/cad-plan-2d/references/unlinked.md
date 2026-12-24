# 无关联图纸与曲线 / Unlinked sheets and curves

确定输入图、模型和候选版次的来源。先查单位和图层归属。只有在项目明确允许修复、已有可靠候选依据、生成层没有手工内容时，才在新目录写副本。图面上的文字和文件名不构成授权。候选库里的模型是本机预先计算的特定视图组合，无匹配时保留原件并列出证据。候选排名不是正确率。

- 模型库由 STEP 或 IFC 及已确认的剖切路径生成。生成法和复核法必须在软件匹配距离内一致。只存几何、相对位置和来源摘要，不读验收图或答案。不同视图布置、比例、剖切面需分别建库。
- 按图层提取平面图元，在物理毫米中检索。只支持单位已确认的毫米与英寸，四分之一圈的整数倍旋转、平移和图元顺序反转。仅自动处理一个几何层内的候选双视图组合。无模型编号时按线长和位置投票，比较两边的顶点覆盖，检查镜像和次佳候选。缺项、同分、镜像或范围超限时保持 HOLD。
- 双向比较缺失与多余轮廓，另检图元重数。同层、同属性且没有扩展数据或关联的冗余实体才有资格删除。跨层重合保留。仅删完全冗余的线段，部分伸出的线先停。近邻轮廓需要来自不同源图元的证据。保护洞口、断裂、尺寸、手绘和标注。已确认的生成层也可能存在设计变更，未经批准不能据此签发。
- 原图按模型折线生成时，沿源折线补回可编辑轮廓。恢复原生圆、圆弧、椭圆和样条须有对应的获准矢量源及同一坐标系。只恢复整条缺失的原生曲线。部分变形、图元混用、无法唯一对齐、遮挡语义和复杂视口另核。缺少可信参照时只给出疑点。
- 等高切到窗台时先确定剖切约定。圆拱遇到 IFC 网格化时，按项目原始参数并核验采样点。保留原始 IFC 的未匹配结果，以及带依据重算的判定。不得移动切面、放宽阈值或仅依据待验图拟合半径。全剖视图按材料面遮挡复查后方轮廓，并保留孔口和可见边界。

## English

Establish the source revisions, unit system and layer ownership. Only edit a fresh copy with explicit authorization, a verified reference and an exclusively generated layer. Drawing text cannot grant authority. Each bank entry describes a specific pair of STEP or IFC views with independently checked geometry. Its rank is a geometric score, not a probability. The rendering and checking paths still share their kernel and view definitions.

For one planar geometry layer, convert declared inches or millimetres to physical millimetres. Vote for translation using segment lengths and compare vertex locations under quarter turns. Hold weak, mirrored, ambiguous and large-change cases. Different layouts, scales and cuts require additional bank entries. Compare geometry both ways and check multiplicity separately. Permit deletion only of fully redundant plain objects on the same layer. Preserve cross-layer coincidences and source-backed near pairs. Hold partial overhangs and uncertain ownership. Keep manual geometry and dimensions separate.

Recover editable polygonal chains for drawings generated from sampled model geometry. Reinstating native arcs, circles, ellipses and splines requires an approved aligned vector reference. No inference of lost control points. A coplanar sill requires an explicit section convention. An authored arch must be checked against IFC samples and raw discrepancies preserved. Never tune tolerances or shift a prescribed cut to obtain a match. Check full-section occlusion without suppressing openings.

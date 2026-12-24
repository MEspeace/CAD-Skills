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

## 使用方法 / Commands

在仓库根目录按既有方式准备 Python 3.12 和 IFC 环境。先按[三维参照](repair.md)生成已确认的两视图布局。为每个候选建立独立文件，目录只放可信的库条目。模型和候选库都要按项目来源核实并保持只读。下例中的两个模型仅演示命令格式。模型输入和第三方图纸不随软件包分发。

Use the [3D reference workflow](repair.md) to prepare confirmed view registrations, one per model and layout. Place at least two trusted entries in a dedicated local bank. Validate and protect the bank separately. The models below are illustrative and not distributed.

~~~powershell
$py = '.\.venv\Scripts\python.exe'
$s = '.\cad-draw-2d\scripts'
New-Item -ItemType Directory -Path bank
& $py "$s/reference_bank.py" a.step a-view.json bank/a.json
& $py "$s/reference_bank.py" b.ifc b-view.json bank/b.json
& $py "$s/unlinked.py" unknown.dxf bank --out scan
& $py "$s/unlinked.py" unknown.dxf bank --out repaired --confirmed-layer L780
& $py "$s/unlinked_dwg.py" unknown.dwg bank --out native --plot-factor 0.2 --confirmed-layer L780
~~~

默认只报告候选和差异。--confirmed-layer 是图层归属确认，层名仅在识别后比对。DWG 入口限使用受支持的简单生成图、AutoCAD 2024 和本地编译的桥。--plot-factor 为图面 1 mm 对应的模型空间单位数，只用于打印。复杂图块、代理对象、外参、自定义布局和任意客户图纸不能从回转测试推定无损。不要使用可疑二进制文件。

Reports are read-only by default. The layer confirmation is checked only after selection. The native bridge needs AutoCAD 2024 and the locally compiled DLL. Plot factor is drawing units per paper millimetre, independent of matching. Use only supported simple sheets. Xrefs, custom layouts, opaque proxies and arbitrary block content are outside these tests.

~~~powershell
& $py "$s/native_curves.py" baseline.dxf received.dxf --sha256 $approvedHash --layer CURVES --out compare
& $py "$s/native_curves.py" baseline.dxf received.dxf --sha256 $approvedHash --layer CURVES --out restored --restore
~~~

$approvedHash 必须来自已确认的同版矢量资料。阅读 review.json 的 status、pending、notices 和 applied。退出 1 表示拦截或错误，候选文件仅诊断。退出 2 表示评审结果。REPAIRED_REVIEW 仍须核对变更后另行签发。MATCHED_SCOPE 只涵盖登记范围。DWG 应重开核对受保护字段和原生尺寸，复检不应再提出修改。

Supply the approved vector hash from revision records. Read review.json. Exit 1 blocks delivery. Exit 2 means review only. REPAIRED_REVIEW requires review before issue. MATCHED_SCOPE applies only to the registered scope. Verify native dimensions and protected fields on reopening and require a second pass with no further edits.

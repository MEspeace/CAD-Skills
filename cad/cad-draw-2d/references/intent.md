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

## 操作 / Commands

在解压根目录使用 [三维环境及原生桥](repair.md)。只读诊断不需事先建立视图库、出图清单和答案。准备可信原始模型目录。只运行模型散列和版次已确认的任务。下例中的图层和打印系数仅演示格式。

Run in the extracted repository using the [3D environment and bridge](repair.md). No stored views or answer file is required. Supply only the relevant trusted original models. The layer and plot factor below are examples.

~~~powershell
$py = '.\.venv\Scripts\python.exe'
$s = '.\cad-draw-2d\scripts'
& $py "$s/intent_review.py" models study.dxf --out scan --workers 3
& $py "$s/intent_review.py" models study.dxf --out copy --workers 3 --approved-layer L563 --trusted-revisions approved.json
& $py "$s/intent_review.py" models study.dwg --out native --workers 3 --approved-layer L563 --trusted-revisions approved.json --plot-factor 0.3333333333333333
~~~

approved.json 是本机已确认的原始 STEP 或 IFC 文件 SHA-256 十六进制摘要字符串数组。不得根据待审图纸反向生成批准清单。一个候选集合可包含多个已核准模型，程序在几何筛选后检查命中的摘要。--approved-layer 表示用户已允许按模型更改该独占生成层，可信的图面依据仍须独立确认。原生路径使用 AutoCAD 2024。--plot-factor 是纸面 1 mm 对应的图形单位数，只用于打印。

检查 summary.json、sources.json 和 sheet/review.json。退出 1 或 HOLD 禁止把诊断目录视为成品。退出 2 表示评审结果，MATCHED_SCOPE 仅表示指定范围一致，REPAIRED_REVIEW 是待复核的副本。源圈缺失且无可核引线、图框整体删除、任意曲线裁切、分数英寸、复杂外参、标题仅在块中、非标准剖切箭头、多个详图、未知视向等须另核。任意平面旋转且有轮廓残留时优先看[即时配准](raw.md)。

approved.json is a JSON array of trusted SHA-256 hex strings from confirmed source revisions. Approval is checked after matching. The layer must be authorized and exclusively generated. A DWG plot factor is drawing units per paper millimetre. Check summary.json, sources.json and sheet/review.json. Exit 1 or HOLD blocks use of intermediate candidates. Exit 2 is review only. MATCHED_SCOPE is limited to the evaluated geometry and REPAIRED_REVIEW is an unissued copy. Multiple, irregular or independently rotated details, missing target rings, unsupported marks, fractional inches, xrefs and hidden block titles require separate review.

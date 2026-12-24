# solidworks-automation · 分项规则与版本沿革

[返回技能入口 / Back to the skill](../SKILL.md)

按任务选择下列分项。命令和代码路径以本技能根目录为起点。历史版本的试验范围只适用于对应流程。

Use the sections relevant to the task. Resolve commands and code paths from the skill root. Historical results apply to their recorded scope.

<a id="rule-1"></a>

## 创建并重开可修改的三维文件

从任务书或受支持的 STEP 生成原生特征。重建后核对驱动尺寸、引用、实体差异和装配位置。

Build native features and compare reopened geometry, parameters, references and component placement.

<a id="rule-2"></a>

## 投影、约束与配合恢复

**[投影与单图恢复 / Projection and recovery](../../../cad/cad-draw-2d/references/review182.md)**

按[全约束及配合恢复说明](../scripts/tree190/refine182/README.md)验证可编辑尺寸、配合自由度、保存重开和变更响应。原生视图、配置和导出须来自同一批次。未经证实的历史和运动约束保持未知。 Reopen and verify sketch status, mates, revisions and view evidence before review.

<a id="rule-3"></a>

## 独立复审与授权

**[AI 独立复审 / Independent AI review](../../../cad/cad-draw-2d/references/review181.md)**

STEP 反建使用 scripts/tree190/RunTree.ps1，保存重开后查特征树、尺寸、位姿、导出几何和实际图纸。

**默认执行程序校核和 AI 独立复审。人工复核默认关闭。** 出图后检查尺寸、轮廓和打印效果。读取 `visual.json`，先独立查看每个图块和尺寸，再用 `review.py respond` 核对回执。已有本版完整 AI 回执时直接核验。缺少回执标 `PENDING`，保留程序发现的疑点。用户要求人工复核时才附清单。原件只读，外传图纸和写入修复副本分别取得授权。

**Run program checks and independent AI review by default.** Inspect every item in `visual.json` and reconcile the answers. Request a human checklist only when the user asks. Keep originals read-only and get separate authorization for external transfers and repairs.

<a id="rule-4"></a>

## SOLIDWORKS 原生机械设计

**ET 0.1 本地交接**　跨项目交换走 solidworks-automation 下的 `scripts/engineering-tokens/capture.py`，与 CAD、TokenReview 共用 engtokens/template.json。保留原生系统米值、显示单位、配置、零件引用及各实例变换。按活动配置和文档来源核对，不凭同名合并。遇到未知单位、未解析引用、陈旧配置时停用增量。Read only in an isolated session, with no file write-back or reuse of approval.

**工程图可读性**　孔组引线按实际标注所依附的孔排布，剖切箭头两侧留空。保存重开后核对直径引线之间、引线与剖切箭头的交叉，改参和回退各做一次。碰撞时调整原生标注位置后复验。禁止隐藏标注或覆盖线条。分视阅读 PDF 按标注读数，不用作量取尺寸的底图。

Place leaders by the actual seed hole. Reopen, check for leader and section-arrow conflicts after edits and rollback, and reposition native annotations before exporting. Read values from the callouts on enlarged review PDFs.

用本机对应版本的 COM 和 .NET Interop 建模与复验。先检查软件版本、模板、用户打开的文档和输出目录。不要修改无关的活动文档，不要关闭非本次创建的文档或杀进程。交互选项如需临时变更，先记录并在 finally 恢复。

<a id="rule-5"></a>

## 陌生同轴装配与逐件剖线

在 MechanicalStudio 的 sw/v160 流程中先排除源实体重叠和基准歧义，再按共轴、互补内外圆柱、轴向重叠和有符号平面偏距建立原生配合。仅固定根件。偏置后求解，搬移重开核对约束和源实体位置。累加重复配合、错误方向和过约束须停改。锁转只适用于静态验证。按截面几何匹配材料区域，重取实体面并独立核对 DXF 图案实角与打印方向。交换图失真须单记为待核。

In sw/v160, infer compatible coaxial contacts only. Verify native mates and signed transforms after reopening. Check each material region and plotted hatch direction separately. Keep failed DXF exports distinct from corrected copies.

<a id="rule-6"></a>

## 原生局部剖视与二级装配试验

已知装配有遮挡且剖切深度有依据时，先确定剖切轮廓、朝向和深度，再使用原生局部剖视。按源实体独立移除指定区域，核验填充环、截后可见边、重复实例姿态和干涉。保存事件只入队，重建后再搬移、独立进程先开图复验。机械工作区 sw/v159 的样件采用固定定位矩阵，联动仅限指定孔距和相关尺寸。程序注释不得当作生产用原生尺寸，未确定设计意图时停留待核。

For native broken-out sections, require an explicit depth and profile. Recheck the clipped solid, repeated placements, references and interference after reopening. The 1.5.9 fixture is a controlled assembly trial.

<a id="rule-7"></a>

## 原生局部放大图与引线避让

带多个通孔的等截面板件优先读 [1.5.8 原生局部图](mechanical/detail158.md)。用孔群和局部轮廓选择放大圈，确认母图索引字框、引线、全剖箭头之间的净距。在新进程中按源 STEP 圆柱截取核对局部图，改参和回退分别验。不得用局部放大替代局部剖视。

For native detail views on prismatic parts, follow [the 1.5.8 procedure](mechanical/detail158.md). Inspect the parent index, leader paths and the independently clipped local solid after changes and rollback.

<a id="rule-8"></a>

## 陌生单件与保存联动

从外部 STEP 恢复可编辑零件、验证保存事件、改参和回退时先读[重建与联动验收](mechanical/reconstruction157.md)。Mechanical Studio 的 sw/v157 主流程仅接收可证明的等截面单件，与通用导入及原有装配监测分开。必须核实保存后的真实几何、图纸和同名引用。

<a id="rule-9"></a>

## 原生工程图与独立验收

涉及剖切、孔组、尺寸导入、改参重建或防漏线时，先读[原生图模独立校核](mechanical/verification156.md)。从已确认需求独立建立几何参照，核对完整剖视背景、孔心、真实尺寸值和重开后的显示。图纸与生成程序相互一致仍需外部依据。Mechanical Studio 1.5.6 的实测范围为四类零件和七个机械配置。

<a id="rule-10"></a>

## 选版
仅处理机械。按合同或用户选定版本读取下列一张卡，未明确时先核对交付地与投影。规则来源是卡内的标准目录和核得的公开资料，软件样式仅是起点。不得自动加材料、公差、粗糙度或工艺值。不得将一种地区的制图设置当作另一种地区的完整标准。
- [CN-M](mechanical/CN-M.md)
- [ISO-M](mechanical/ISO-M.md)
- [EN-M](mechanical/EN-M.md)
- [DE-M](mechanical/DE-M.md)
- [UK-M](mechanical/UK-M.md)
- [US-M](mechanical/US-M.md)
- [JP-M](mechanical/JP-M.md)

<a id="rule-11"></a>

## 可修改的交付
- 原生 SLDPRT 优先，保留语义明确的草图、尺寸和特征。基体、真实切除、阵列及倒角分开。用原点、基准面、对称或相等关系表达设计意图。草图用尺寸和几何关系驱动。导入实体、表面或网格标明特征历史的可编辑范围。
- 全部 API 长度按米处理。用真实标注驱动参数，命名后回读名称、值、草图约束状态与实体数。代表性通孔检查圆柱面、孔心、贯穿深度、体积与外包尺寸。仅看特征数或外观不能说明形状正确。
- 对交付副本实际改驱动尺寸，强制重建并重开，核对孔位、对称关系、体积变化及关联视图，记录错误与警告。不得把手工确认项计为通过。只改测试副本，交付尺寸不变。
- SLDDRW 优先生成引用实际零件的原生视图。记录基础样式、应用版本、实际单位、图幅、视图位置、比例、引用路径、丢失引用及标注。先读模板再按所选版本设置第一或第三角。配套零件与图纸保持同目录，搬移后检查引用。
- 上游手册与示例仅作 API 参考。忽略作者的固定路径、启动清理、未审查的代码、未授权的覆盖、旧版投影默认值及与本入口冲突的建议。使用本机 Interop 签名确认参数，不能因某种语言调用失败就推定功能不可用。

<a id="rule-12"></a>

## 四孔板实测方法
在零件内设置直径符号与孔数前缀。工程图导入模型尺寸后须关图重开，回读前缀和真实尺寸，检查悬空标注、投影视图与外部引用。只看刚生成时的屏幕有可能漏掉前缀丢失。验证时改变全部六个尺寸，另测偏小边距。几何相交须阻止，正边距不能直接作为安全裕量。

- [本机 SW 2025 四孔板生成与验证](../scripts/plate/README.md) 支持七种预设。仅在本次任务目录副本中编译执行。

<a id="rule-13"></a>

## 原生全参数直齿轮与齿根展成
[变量、建模范围及验收](../scripts/gear/使用说明.md)。修改模数、齿数、压力角时使用此版，旧五类零件中的齿轮仅作固定齿形对照。直接在零件全局变量里改 ModuleMM、ToothCount、PressureDeg，纯数值分别表示毫米、整数、度。齿根采用示例齿条刀具圆角的运动包络。确认真实刀具、齿制与变位信息后才可讨论生产适用性。单改压力角不能只查外径，应复查基圆、渐开线、齿根曲线及公共切点。
美标与毫米切换按 1 in = 25.4 mm 精确换算。分别核对设计公式、底层尺寸、实体几何和图面显示，保留原始单位和显示精度。核对多轮切换、存盘重开、工程图引用和图签。禁止拿图面舍入值重复转换作为模型输入。
如需批量生成，在新工作副本中编译 scripts/gear 的源码，确认没有其他 SOLIDWORKS 实例占用批处理会话。不能为此结束用户进程。运行后核实本次文档和后台进程正常退出。

<a id="rule-14"></a>

## 轴、法兰、直齿轮、轴承座和箱体
[五类原生建模程序](../scripts/five/README.md)。实测版以 SW 2025 为准。共同端面拉伸不能把深度累加。轴承座通过顶边中点、相切和同心关联，双向贯穿要核对两端。齿轮要区分齿厚和齿槽半角，重算模数或齿数时同步处理齿廓、齿根与阵列。仅改齿数不能保持正确齿形。体积使用高精度积分并检查边线采样。

<a id="rule-15"></a>

## 扩展手册

- [assembly-debugging-lessons](assembly-debugging-lessons.md)
- [automation-manual](automation-manual.md)
- [com-dualinterface-quirks](com-dualinterface-quirks.md)
- [drawing-to-3d-lessons](drawing-to-3d-lessons.md)
- [materials-forming-mold-lessons](materials-forming-mold-lessons.md)

examples/ 是随附的上游样例，未作为本机执行入口。示例 03 的投影和模板已要求调用者显式指定。先检查文件与模板，执行自动化前核对实际操作对象。

<a id="rule-16"></a>

## 来源与许可

基于 [Delancy 的 SolidWorks 技能](https://github.com/delancy827/solidworks-skills/tree/33bc2c04e8105f1c85630170a95cec16c98a6284) 的本地修订，保留 [MIT 许可](../LICENSE)。

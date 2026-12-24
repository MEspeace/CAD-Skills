# CAD Skills 1.8.3 Preview

双击根目录的 `Install.cmd`，将四个 CAD 技能、两个 SolidWorks 技能与工程 Token 引擎安装到同一环境。支持单客户端、项目安装、离线依赖及回滚。旧版两技能安装方法见[便携版说明](docs/SETUP.md)。

Run `Install.cmd` at the repository root for all six skills and the shared engineering review engine. Select one client or both, prepare an offline kit and roll back the latest update.

# CAD Skills 1.8.2-local

[投影、纸面与单图恢复 / Projection, print and recovery](cad-draw-2d/references/review182.md)

机械图新增原生视图见证、连续虚线校核、密集区域放大及工作副本恢复。模型、任务要求和图纸分别核对。默认执行程序校核和 AI 复审，人工复核按需开启。

This update adds native view evidence, plotted dash checks, crowded-path details and guarded restoration on private copies.

# CAD Skills 1.8.1-local

[通用审图 / Dynamic review](cad-draw-2d/references/review181.md) · [建模及绘图 / Drawing](cad-draw-2d/SKILL.md) · [规则 / Planning](cad-plan-2d/SKILL.md)

本地复核版。新引擎按实际结构出具台账，重开检查，按区域审阅真实打印图。未经授权不调用外部模型。六个本地技能共用完整套件中的 shared 库和工程入口，单独安装旧版两个技能无法获得跨软件能力。1.8.0 的固定模板接口仍可按其限制单独使用。

The complete local kit includes shared engineering adapters, guarded native repair and a STEP feature recovery route. Keep the directory structure. Unresolved geometry and visual alerts require review.

# 1.8.0-local · 规划和绘图 / Planning & drafting

[使用说明 / Workflow](cad-draw-2d/references/mcp180.md) · [规划技能 / Plan](cad-plan-2d/SKILL.md) · [绘图技能 / Draw](cad-draw-2d/SKILL.md)

按需加载配置、规划、出图与审图工具。入口仍可离线使用。原二维任务与配套机械图已接入绘图阶段观察。默认只读，修改仅限新输出或检查点副本。该版按预案修改 DWG 的范围为 OFFSET-180 复核页。

Load drafting tools on demand. Observe the existing DXF, plan and draw to a new folder, reopen and review. Stdio MCP defaults to read-only. Native repair is limited to explicitly bound offset-section review sheets. Optional provider calls must be authorized separately.

# 1.7.1-local · 机械任务先配置 / Setup before geometry

[1.7.1-local · 机械任务启动规则 / Mechanical startup](cad-draw-2d/references/startup171.md) · [预设 / Preset](cad-draw-2d/references/startup171.json) · [图纸目录 / Sheet register](cad-draw-2d/references/project171.json)

1.7.1 接到任务后先配置图纸要求、图层线型线宽、字体和字高、标题栏、标注顺序、尺寸链与装配明细，再建模出图。该版本七种机械配置用双销定位件各实画一张 A3 零件图和一张 A1 总装图。试验版未发布，均保留生产复核。

Freeze sheet, font, line, title, dimension and parts-list settings before modeling. The seven mechanical profiles were tested on an A3 part and a matching A1 assembly of the same fixture family per profile. Review only.

# 1.7.0-local · 机械先建模再出图 / Model-first mechanical review

[1.7.0-local · 机械先建模再投影 / Model first](cad-draw-2d/references/triangle170.md) · [原文校核 / Original brief](cad-draw-2d/references/intent170.md) · [图模校核 / Projection audit](cad-draw-2d/references/projection170.md)

本机试验版。七个机械配置使用同一入口。受控板件可执行三方校核，只有 STEP 的复杂件仅报告几何范围。未授权生产或发布。

Local evaluation only. Supported plate briefs have three evidence checks. Imported STEP samples receive geometry-only review. No production approval or release.

# 1.6.3-local · 机械几何表达与全特征清点 · Unpublished

[1.6.3 斜向选视 / Inclined views](cad-draw-2d/references/inclined163.md) · [原面防漏 / Coverage](cad-draw-2d/references/coverage163.md) · [斜槽与凸台 / Slots and bosses](cad-draw-2d/references/shape163.md)

逐实体清点 STEP 原面，分开记录直接出图、仅识别和未覆盖的结构。新增任意孔向的真形与剖视、受支持的腰槽和柱台标注。修正内环误填并复核实际打印空白。旧版遇到登记外的结构会暂停。工艺信息只按任务输入处理。

Inventory STEP faces by body, preserve gaps in evidence, and verify axial sections, planar detail and supported obround slot and boss studies. Check printed voids as well as positive ink. Keep manufacturing decisions with the job owner. This build is for local review.

# 1.6.2-local · 机械孔位与工序 · Unpublished

[1.6.2 多向孔位 / Hole locations](cad-draw-2d/references/bore162.md) · [跨页标注 / Dimension ownership](cad-draw-2d/references/ownership162.md) · [工序与装夹 / Operation drawings](cad-draw-2d/references/process162.md)

对原生投影与 STEP 逐项核回孔心和槽端，分开校核尺寸归属和数值。按有依据的工序组织加工、找正和终检。新增尺寸块内部延伸线与其他数字的碰撞检查。示例采用合成工艺记录。

Reconcile native axial location sheets with STEP, assign each controlled span to its view and stage, and check dimension extension strokes against other labels. The operation examples use synthetic manufacturing records.

# 1.6.1-local · 机械选图与尺寸链 · Unpublished

[1.6.1 选图与原生尺寸 / View selection](cad-draw-2d/references/expression161.md) · [尺寸链 / Dimension chains](cad-draw-2d/references/chain161.md) · [文字出图 / Plate inputs](cad-draw-2d/references/brief161.md) · [技术要求 / Technical notes](cad-draw-2d/references/requirements161.md)

按打印尺度和内部遮挡判断是否增设局部图。将有依据的功能跨距锁入尺寸链。中英文受控板件描述可出 STEP 和原生三视图。新增配合极限、基准与技术要求核对。状态仅为复核。没有制造依据时不补填。

Choose a detail only when there is a specific reading need. Check functional spans and their supporting evidence. Controlled Chinese and English plate inputs produce STEP and native orthographic views. Synthetic fit and process cases do not confer manufacturing approval.

# 1.5.7 机械多段剖与曲面检查 · Unpublished

[1.5.7 阶梯剖与独立验收 / Offset sections](cad-draw-2d/references/offset157.md) · [程序入口 / Commands](cad-draw-2d/references/run157.md) · [三向尺寸与曲面 / Feature evidence](cad-draw-2d/references/size157.md)

七组机械单件与多实体装配。51 张主图页，71 份故障 DWG。独立校验阶梯剖、原生尺寸、几何和显示，保留人工设计确认。

Seven mechanical profiles, with one part and one multi-solid assembly per profile. Geometry remains in review.

# 1.5.6 机械独立复核 · Local only

[独立复核要求 / Independent checks](cad-draw-2d/references/review156.md) · [命令 / Commands](cad-draw-2d/references/run156.md)

- 全剖包含保留半体的可见轮廓。方向、填充、后方可见线及三向投影在原生回读后独立核对。圆柱面增加直径、轴向跨度和投影中心验收。
- 七个机械配置做本地复测，14 个不同来源文件与一件回归件共 34 页。26 张真实 DWG 错图均检出，另测 45 个三视图内存删线反例。模型和故障副本不在本源码包中。
- Reconstruct the retained solid and check the reopened drawing independently. Seven mechanical profiles were exercised. Local review only. Non-mechanical workflows retain their previous test scope.

# 1.5.4 本机复核 · Unpublished

[使用方法 / Workflow](cad-draw-2d/references/coord154.md) · [测试记录 / Evaluation](docs/REVIEW154.md)

按孔段规划进刀方向，筛查刀杆刀柄干涉，核对装配接口。新增共坐标 IFC、吊锚配筋、接缝及机电穿板专项。
Adds axial access planning, tool screening, assembly interfaces and coordinated IFC detail reviews for lifting anchors, seams and service penetrations. Review use only.

# 1.5.3 本机复核 · Unpublished

[使用方法 / Workflow](cad-draw-2d/references/measured153.md) · [复核记录 / Evaluation](docs/MEASURED153.md)

增加分径实体探测、相交材料复算、门窗和墙板节点、IFC 复合墙分层。保留无法确认的设计条件。
Added guarded bore probes, local overlap checks, opening and wall junctions and layered IFC detail sheets. Project decisions remain pending.

# 1.5.2 本地验证 · Unpublished

[入口 / Commands](cad-draw-2d/references/detailed152.md) · [验证和限制 / Evaluation](docs/DETAILED152.md)

新增轴向剖面、加工特征建议、装配实体截切与后方可见线、建筑四向立面、补充楼层、楼梯冲突核对及同版打印比较。
Added axial form checks, assembly sections with retained geometry, four building elevations, extra plans, stair discrepancies and paired print comparison. Review use only.

# 1.5.1 本地验证 · Unpublished

[深化出图 / Detailed drafting](cad-draw-2d/references/production.md) · [实测 / Evaluation](docs/PRODUCTION.md)

增加坐标和孔段表、装配实例与分解图、门窗宿主核对、墙体尺寸链。交付结果供工程复核。

Adds axis and station tables, assembly instances and exploded views, opening checks and wall chains. Engineering review is required.

# 1.5.0 本地出图验证 · Unpublished

[自动出图 / Automated drafting](cad-draw-2d/references/drafting.md) · [实测 / Evaluation](docs/DRAFTING.md)

新增主视图筛选、孔轴清单、实体编号、建筑详图及逐图元和打印检查。新路径仅交付工程复核稿。

Adds ranked views, a cylindrical feature register, indexed bodies, architectural details and drawing plus plot verification. All outputs require engineering review.

# 1.4.7 本地验证 · Unpublished

[单张残图 / Single damaged sheet](cad-draw-2d/references/single.md) · [实测数据 / Evidence](docs/SINGLE.md)

增加只读重线、平移、镜像和墙线核对。限定布局可从同图的配作、手性、尺寸和详图索引推导部分改动。

Read-only screening now covers duplicates, offsets, symmetry and wall clues. A constrained layout supports partial reconstruction from mates, handedness, dimensions and indexed details. Engineering review remains essential.

# 1.4.6 本地验证 · Unpublished

[部分恢复与同版互证 / Partial recovery](cad-draw-2d/references/partial.md) · [受控回归 / Regression results](docs/PARTIAL.md)

多切高时按整条路径保留共同改动。重损图可据原生尺寸界点修复主体。详图缺乏定位依据时保留空白。附加同版受损图须单独批准，所有结果仍需复核。

Compare complete edits across possible levels. Use native dimension witnesses for the full views. Keep an unlocated detail blank unless a trusted damaged peer supplies sufficient evidence. All outputs require review.

# 1.4.5 本地验证 · Local only

[空白视图恢复 / View recovery](cad-draw-2d/references/intent.md) · [验证记录 / Verification](docs/INTENT.md)

# 1.4.4 本地验证 · Local only

[即时匹配与操作 / On-demand matching](cad-draw-2d/references/raw.md) · [验证结果 / Local evidence](docs/RAW.md)

# 1.4.3 本地验证 · Local only

[新盲测 / Anonymous drawing trials](docs/UNLINKED.md) · [执行方法 / Commands](cad-draw-2d/references/unlinked.md)

# 更新日志 / Changelog

## 1.4.2 local · 未发布 / Unpublished

新增 IFC 水平与竖向切面、STEP 及 IFC 双向检查、受管线副本修复和 DWG 重开核查。[测试说明 / Evidence and scope](docs/REPAIR.md)


## 1.4.1-beta · 候选 / Candidate

- 修复轴套剖视图 6 段漏线，增加独立剖视投影和缺线、多线定位。Restored six missing rim edges and added independent section projection and discrepancy coordinates.

- 14 套地区标准卡和三份中国机械附录均增配英文全文。另用 28 张 DWG 复核双语输出。Added full English counterparts for all 14 regional cards and three CN-M annexes. Checked 28 regional DWGs.
- 按实际 DIMZIN 识别省略前导零的尺寸，补充剖面直径符号核验。Verify leading-zero suppression against DIMZIN and check diameter prefixes in sectional views.

- 按稳定图元标识校核数值、尺寸块和显示文字，覆盖倍率、换字、数字互换、直径前缀与小数精度。Check dimension identity, measurements, text, scale, diameter prefixes and precision.
- 分层明细增加独立配置列，保留连续页表头，校验原始输入及父子层级。Preserve configuration in a separate column, repeat headers and verify source rows and hierarchy.
- 为剖切箭头预留空间，避免剖切字母压线。Keep cutting labels clear of projected geometry.
- 支持中文和空格路径，改用单元格边框的边距设置。Support Unicode paths and spaces and use the current cell margin API.
- 增加中英文入门文档、独立安装脚本、环境检查、可复现试件、离线测试和 CI。Add bilingual onboarding, environment checks, original examples, repeatable tests and local installation.

## 1.4-beta

增加 CN-M 高级候选剖面、原生公差框、明细表和自动排版。Introduced the CN-M section, native table and tolerance frame workflows with automatic placement.

## 1.4.1-beta · 原生图实测 / Native test

Windows 与 AutoCAD 2024 保存重开 5 张对照图和 6 张错图，指定错误全部检出。升级原生桥需用配套源码重新编译本机 DLL。[实测记录](docs/VERIFICATION.md)

Five controls and six altered drawings were saved and reopened in AutoCAD 2024. All injected changes were detected. Rebuild the local DLL when upgrading the native bridge.

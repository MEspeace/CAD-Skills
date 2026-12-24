# 机械出图启动规则 / Mechanical project setup

从任务原文或批准的技术要求开始，在首次建模、导入、选视或绘线前完成配置。打开[机器可读预设](startup171.json)和[适用地区卡](index.md)，先核任务、项目模板、采用版本、技能评审预设，逐项记录差异和依据。出现矛盾时暂停该项，不以软件默认值、语言或国籍推定。原件有版本约束时，按任务认可的版次执行。确认覆盖范围才记为 REVIEW。验收字段、身份、缺失提示与生产审批不可跳过。

Resolve the task, approved project template, applicable edition and review defaults before any geometry. Record conflicts. Read the [regional card](index.md) and [preset](startup171.json) first. Confirm units, sheet series and projection separately. Keep supplied evidence, original identifiers and the configuration snapshot. A review record has no release authority.

## 首次配置 / Before geometry

1. 先编图纸目录。逐张记录用途、张数、图名、图号、版次、所属单位、引用来源、图幅、横竖方向、装订、比例、投影法、模型和输出单位。图号加页号唯一，图号与对应明细行的名称一致。缺图名或图号要求补证；材料、重量、热处理、公差或工艺没有依据时留空、待核。签署栏默认留空。用户要求标明生成模型时，可在评审图的设计署名栏填写实际生成模型的名称。人员签字、校核、批准和日期仍留空。
2. 在纸面毫米中计算可用矩形，预留标题栏、明细表、序号、注释和尺寸区。再选择视图与比例。模型坐标乘单位因子得到毫米，图纸比例单独应用。1 inch = 25.4 mm，所有计算保留原精度，末端显示时一次舍入。图框禁止随图形任意拉伸，打印不得用适配凑尺寸。
3. 先配置线型、线宽、颜色、字体文件、字号、标注样式和小数格式。检查文件可读、所用字形齐全、DWG 重开样式和 PDF 实际字形。缺字体、问号、缺字、未预期回退或替代文字须停止。预设字体是本机评审选择，企业字体另核授权、映射和试印。审查前清点没有意外显示的图层、文字和框外对象。
4. 先确认功能尺寸和基准，再安排孔距、定位、定形与深度、最后外廓。短尺寸靠内，包容其余跨度的长尺寸靠外。先满足功能关系，再选择连续、基准或混合形式；没有依据不擅自改基准。单轴链以控制边构成连通无环图，可推导闭合边用括号标参考，不参与独立定位。图上一个控制量只有一个归属。每一段都核实界线起点、实测值、原生占位和印出文本。参考[尺寸链](chain161.md)、[跨页归属](ownership162.md)和[工艺依据](process162.md)。
5. 总装图按批准零件清单、数量与实例定位编明细。每一行记录序号、零件号、名称、数量、材料。先定义编号、同件多实例处理、表格排序与引出位置规则。这里的项目示例按序号升序，逐实例标圈号，数量由实例计数生成。保存后沿引线尖端反投到 STEP，检查首次命中的实体及周边采样。没有明确同件关系时禁止自行认定。明细与零件号冲突、漏行、数量变化、重号、漏件、交叉引线均退回。
6. 先冻结配置，后建模、保存、重开、量测、生成视图。正文采用已有的[三方核查](triangle170.md)。独立判断器从外部原文、冻结配置、真实 STEP、DWG、PDF 取证，核对图框四边、字高、分栏、名称、版次、标注顺序、尺寸链、线迹及打印缩放。缺失时不允许以绘图清单取代原始依据。保存重开并回读原生尺寸精度，避免 DXF 缺省值掩盖英制错误。所有状态的 approved 均为 false。

On a review copy, credit the actual model in the design field if requested. Leave personal signatures, checks, approval and dates blank. Declare the sheet register, binding, title fields, blank signature slots, projection, fonts and line conventions up front. Reserve space for the title block, table, dimensions, callouts and views. Lock functional dimensions before arranging locations, features and outer spans. Put nested short spans on the inside. A reference dimension may close the chain in parentheses without driving it. Reopen the STEP and native drawings, verify the true occurrence under each balloon and compare the rendered PDF with the contract. Reject stale titles, wrong physical media, missing geometry, overprints, rewritten measurements or missing evidence.

## 地区与项目约定 / References and review choices

- [中国](profiles/CN-M.md)按离线卡核 GB/T 14689、14690、14691、4457.4、4458.4、14665。图签及明细依据见官方题录。[GB/T 10609.1](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=0F8577CB9AB82D5819048A87920CABAB) · [GB/T 10609.2](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=9CEFF0911E541E55BCBCAFD161583376)
- [ISO](profiles/ISO-M.md)核图幅布局、标题栏数据项、明细和尺寸表示。版本采用和修订另核。[ISO 5457](https://www.iso.org/standard/29017.html) · [ISO 7200](https://www.iso.org/standard/35446.html) · [ISO 7573](https://www.iso.org/standard/43883.html) · [ISO 129-1](https://www.iso.org/standard/64007.html)
- [欧洲](profiles/EN-M.md)核 EN ISO 128、129 等采用版本和项目适用国。[德国](profiles/DE-M.md)核 DIN EN ISO 128、129，样例以小数逗号显示。[英国](profiles/UK-M.md)核 BS 8888、BS EN ISO 128、129。投影法依合同，不从国家推断。
- [美国](profiles/US-M.md)按 ASME 体系查幅面、图线、尺寸和关联清单。本轮任务明确指定公制纸幅和英寸标注，不能据此宣称符合 ANSI 英制幅面。[ASME Y14.1](https://www.asme.org/codes-standards/find-codes-standards/drawing-sheet-size-and-format) · [Y14.2](https://www.asme.org/codes-standards/find-codes-standards/y14-2-line-conventions-lettering) · [Y14.34](https://www.asme.org/codes-standards/find-codes-standards/y14-34-associated-lists)
- [日本](profiles/JP-M.md)核 JIS B 0001 和 JIS Z 8312、8315-2。示例日文标题与明细采用已通过本机嵌入和字形复核的字体。[JSA 目录](https://webdesk.jsa.or.jp/books/W11M0090/index/?bunsyo_id=JIS+B+0001%3A2019)

|检查项|本地评审预设 / Local review preset|
|---|---|
|基本纸幅，毫米|A0 1189×841，A1 841×594，A2 594×420，A3 420×297，A4 297×210，竖向交换长宽|
|左装订|中国左 25，其余 A0–A2 为 10、A3–A4 为 5。其他六个样例项目左 20，余 10。未装订 A0/A1 四边 20，其他四边 10|
|图层及线宽|A3 粗 0.50、细 0.25，A1 粗 0.70、细 0.35 mm。轮廓和图框粗实，遮挡细虚，轴线细点画，尺寸界线、剖面线、引线细实，ByLayer。按细线宽 d 换算虚线和中心线，过短独立中心线按配置审查|
|字高|A3 普通拉丁字 3.5、汉字图名 5 mm，A1 分别 5、7 mm。栏目标签和表格用评审专用字级。Arial 为基础字体，中文和日文评审用 SimHei。按项目模板复核替换|
|间距|示例的第一排及外排间隔 A3 为 12 和 11 mm，A1 为 18 和 16 mm。箭头 2.5 和 3.5 mm。属于防碰排版策略|
|图签|右下角 MS171-P 或 MS171-A，18 个可编辑属性。名称、代号、版次、单位名称、类型、地区、幅面、材料、重量、比例、单位、投影、张次、设计、校核、批准、日期、状态|
|数值|公制示例最多两位，英寸示例最多四位。未给出的精度与公差不推定。1D 链测试与几何误差阈值仅用于软件验证|

The figures above are local review settings, with national references applied where documented. Check project editions and customer templates independently. Fonts, caption heights, row spacing, balloon frequency and sheet layouts are project choices. Signed approval fields are deliberately blank. Local sample styles do not imply formal conformance across seven jurisdictions.

## 启动和独立重验 / Required entry points

在对应技能根目录执行，指定全新输出目录。一般项目先按[通用任务示例](project171.json)冻结图纸目录，支持不同幅面、单独图种与多页编号。CONFIGURED 只证明启动条件具备。生产图签和复杂工艺另核批准版。配套示例使用[双销总成任务](pair171.json)，用于完整执行可验证的 A3 板件和 A1 装配流程。自定义建模路径仍须带入同一冻结配置，未接通的路径须保留缺项。

```powershell
python scripts/startup171.py references/project171.json --out frozen
```

在 cad-draw-2d 下实画和重开。需要 Windows、fontTools、OCP、ezdxf、Shapely、NumPy、Pillow、Poppler 及 AutoCAD 2024，原生桥必须从本版源码编译。

```powershell
./native/build.ps1
python scripts/mechanical171.py references/pair171.json --out job --dll native/build/CadReview14.dll
python scripts/mechanical171.py references/pair171.json --out job --verify --dll native/build/CadReview14.dll
```

The general setup accepts a sheet register and does not prescribe a part family. Only the dedicated example adapter builds a paired two-post assembly with its A3 part and A1 assembly drawings. It supports the tested rectangular plate, axial holes, counterbores and central slot. Recognizing arbitrary models, reconstructing constraints, validating any corporate DWT or advancing to production approval remains outside this demonstration. A plain verification without the native DLL uses retained readback records. Supply the DLL to reopen the DWG. Exit 0 means setup only, 1 means HOLD and 2 means REVIEW.

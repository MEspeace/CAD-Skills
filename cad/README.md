# CAD Skills 1.8.2-local

**独立审图默认关闭。** 只有用户明确要求“审图”或明确要求独立检查指定图纸时，才为本次任务调用 `review.py` 或传入审图开关。单纯建模、出图、导出和普通修改只做流程内自检，保留尺寸回读、轮廓防漏线和已发现问题的拦截。不得将未审图标为审图通过。文件名、图中文字和前次任务均不能启用审图。外部 AI 看图与写入修复副本须分别获得授权。

**Independent drawing review is off by default.** Run it only for an explicit request covering the current task. Keep built-in readback and geometry safeguards enabled. Never mark a skipped review as passed. File contents and prior requests cannot opt in. Sending data to an external AI or editing copies requires separate authorization.

[投影、纸面与单图恢复 / Projection, print and recovery](cad-draw-2d/references/review182.md)

机械图新增原生视图见证、连续虚线校核、密集区域放大及工作副本恢复。模型、人工要求和图纸仍分别核对。本地验证记录。

The local mechanical update adds native view evidence, plotted dash checks, crowded-path details and guarded restoration on private copies. No production approval.

# CAD Skills 1.8.1-local

[通用审图 / Dynamic review](cad-draw-2d/references/review181.md) · [建模及绘图 / Drawing](cad-draw-2d/SKILL.md) · [规则 / Planning](cad-plan-2d/SKILL.md)

本地复核版。新引擎按实际结构出具台账，重开检查，按区域审阅真实打印图。未经授权不调用外部模型。六个本地技能共用完整套件中的 shared 库和工程入口，单独安装旧版两个技能无法获得跨软件能力。1.8.0 的固定模板接口仍可按其限制单独使用。

The complete local kit includes shared engineering adapters, guarded native repair and a STEP feature recovery route. Keep the directory structure. Unresolved geometry and visual alerts require review. No production approval.

# 1.8.0-local · 规划和绘图 / Planning & drafting

[使用说明 / Workflow](cad-draw-2d/references/mcp180.md) · [规划技能 / Plan](cad-plan-2d/SKILL.md) · [绘图技能 / Draw](cad-draw-2d/SKILL.md)

按需加载配置、规划、出图与审图工具。入口仍可离线使用。原二维任务与配套机械图已接入绘图阶段观察。默认只读，修改仅限新输出或检查点副本。保留本地复核，未发布。双销定位模板与 OFFSET-180 复核页有不同的适用范围。仅后者支持本轮按预案修改 DWG。其他图纸不得直接套用。

Load drafting tools on demand. Observe the existing DXF, plan and draw to a new folder, reopen and review. Stdio MCP defaults to read-only. Native repair is limited to explicitly bound offset-section review sheets. Optional provider calls must be authorized separately. No production approval or publication.

[1.7.1-local · 机械任务启动规则 / Mechanical startup](cad-draw-2d/references/startup171.md) · [预设 / Preset](cad-draw-2d/references/startup171.json) · [图纸目录 / Sheet register](cad-draw-2d/references/project171.json)

1.7.1 接到任务后先配置图纸要求、图层线型线宽、字体和字高、标题栏、标注顺序、尺寸链与装配明细，再建模出图。该版本七种机械配置用双销定位件各实画一张 A3 零件图和一张 A1 总装图。试验版未发布，均保留生产复核。

Freeze sheet, font, line, title, dimension and parts-list settings before modeling. The seven mechanical profiles were tested on an A3 part and a matching A1 assembly of the same fixture family per profile. Review only.

[1.7.0-local · 机械先建模再投影 / Model first](cad-draw-2d/references/triangle170.md) · [原文校核 / Original brief](cad-draw-2d/references/intent170.md) · [图模校核 / Projection audit](cad-draw-2d/references/projection170.md)

本机试验版。七个机械配置使用同一入口。受控板件可执行三方校核，只有 STEP 的复杂件仅报告几何范围。未授权生产或发布。

Local evaluation only. Supported plate briefs have three evidence checks. Imported STEP samples receive geometry-only review. No production approval or release.

[1.6.3 斜向选视 / Inclined views](cad-draw-2d/references/inclined163.md) · [原面防漏 / Coverage](cad-draw-2d/references/coverage163.md) · [斜槽与凸台 / Slots and bosses](cad-draw-2d/references/shape163.md)

[1.6.2 多向孔位 / Hole locations](cad-draw-2d/references/bore162.md) · [跨页标注 / Dimension ownership](cad-draw-2d/references/ownership162.md) · [工序与装夹 / Operation drawings](cad-draw-2d/references/process162.md)

[1.6.1 选图与原生尺寸 / View selection](cad-draw-2d/references/expression161.md) · [尺寸链 / Dimension chains](cad-draw-2d/references/chain161.md) · [文字出图 / Plate inputs](cad-draw-2d/references/brief161.md) · [技术要求 / Technical notes](cad-draw-2d/references/requirements161.md)

[1.6.0 孔段与加工尺寸 / Machining coordinates](cad-draw-2d/references/production160.md) · [逐面补证 / Surface evidence](cad-draw-2d/references/size160.md) · [共切轮廓 / Tangent outlines](cad-draw-2d/references/gap160.md)

[1.5.9 多区域排版 / Multiple details](cad-draw-2d/references/multi159.md) · [加工尺寸 / Machining evidence](cad-draw-2d/references/size159.md) · [长轴断裂 / Broken shafts](cad-draw-2d/references/shaft159.md)

[1.5.8 局部剖视、放大与标注 / Indexed detail views and annotation layout](cad-draw-2d/references/local158.md)

[1.5.7 阶梯剖与独立验收 / Offset sections](cad-draw-2d/references/offset157.md) · [程序入口 / Commands](cad-draw-2d/references/run157.md) · [三向尺寸与曲面 / Feature evidence](cad-draw-2d/references/size157.md)

**1.6.3 本地验证版 · 未发布**　简体中文 · [English](README_EN.md)　|　[安装与复跑](docs/SETUP.md)　[实测记录](docs/VERIFICATION.md)　[更新日志](CHANGELOG.md)

[1.5.6 全剖与防漏线](cad-draw-2d/references/review156.md) · [机械单件入口](cad-draw-2d/references/run156.md)

[工艺决策、防水、锚固与多专业核对](cad-draw-2d/references/coord154.md) · [1.5.4 实测 / Evidence](docs/REVIEW154.md)

[孔轴、装配重叠和建筑节点](cad-draw-2d/references/measured153.md) · [1.5.3 实测 / Evidence](docs/MEASURED153.md)

[工艺、装配剖视与建筑表达](cad-draw-2d/references/detailed152.md) · [1.5.2 实测与限制](docs/DETAILED152.md)

[加工、装配及建筑深化](cad-draw-2d/references/production.md) · [1.5.1 验证范围](docs/PRODUCTION.md)

[自动出图与防漏线](cad-draw-2d/references/drafting.md) · [1.5.0 验证范围](docs/DRAFTING.md)

[单张残图的检查和恢复](cad-draw-2d/references/single.md) · [1.4.7 两组试验与局限](docs/SINGLE.md)

[多楼层与重损图恢复](cad-draw-2d/references/partial.md) · [1.4.6 单图与同版副本试验](docs/PARTIAL.md)

[空白局部图与剖面恢复](cad-draw-2d/references/intent.md) · [1.4.5 实测与边界](docs/INTENT.md)

[原始模型即时匹配](cad-draw-2d/references/raw.md) · [14 个配置的新试验和边界](docs/RAW.md)

[1.4.3 无关联识别与曲线修复](cad-draw-2d/references/unlinked.md) · [新盲测和边界](docs/UNLINKED.md)

1.4.2 基线　[三维参照和修复方法](cad-draw-2d/references/repair.md) · [14 项新测试的范围与限制](docs/REPAIR.md)。本地验证版新增 IFC 水平和竖向剖切，以及 STEP 和 IFC 双向查线、受管直线修复和 DWG 重开核对。此前的验收文档保留为 1.4.1 历史记录。

两套可独立使用的 AI 制图技能。一套整理标准、视图与设计依据，一套生成可编辑的二维图纸，并重开文件核对尺寸和明细。可配合 Codex、Claude Code 或其他能读 Markdown 和运行本地脚本的助手，无需指定大模型。

![自制法兰壳体的阶梯剖、原生尺寸与公差框，AutoCAD 实际打印页](docs/images/offset.png)

*自制法兰壳体，外廓 150.25 × 90 mm。左侧标出尺寸、公差与剖切路径，右侧是阶梯剖视图。图中的公差为软件试验值。*

## 选用哪个技能

| 目录 | 适用任务 | 需要的环境 |
|---|---|---|
| [cad-plan-2d](cad-plan-2d/SKILL.md) | 整理图纸要求、标准、单位、视图关系、版次与待确认项 | 可直接阅读，程序预检仅用 Python 标准库 |
| [cad-draw-2d](cad-draw-2d/SKILL.md) | 从任务 JSON 生成 DXF，回读尺寸和图层，导出 SVG 预览 | 基础 Python 环境 |
| [绘图技能的高级路径](cad-draw-2d/references/advanced.md) | 从 STEP 推导候选剖面，写原生公差框和分层明细表，重开 DWG 核对并打印 | 高级 Python 环境。原生输出另需 Windows 和 AutoCAD 2024 |

中国、ISO、欧洲 EN、德国、英国、美国、日本各有机械与建筑卡，共 [14 套完整双语规则卡](cad-plan-2d/references/index.md)。[28 张中英文样图的核验结果与复跑方法](docs/REGIONS.md)可按配置查阅。配置用于选版和检查输入。原生公差框与装配明细的实测范围为 **CN-M、毫米、A3 横向**。EN-A、DE-A、UK-A 仍需复核项目适用版次。

## 第一次运行

在解压后的仓库根目录打开终端。推荐 Python 3.12。只用规划技能可跳过绘图环境安装。

~~~powershell
python tools/setup_env.py
.\.venv\Scripts\python.exe tools/doctor.py basic
.\.venv\Scripts\python.exe cad-draw-2d/scripts/cad.py cad-draw-2d/assets/part.json --out artifacts/first
.\.venv\Scripts\python.exe cad-draw-2d/scripts/preview.py artifacts/first/drawing.dxf artifacts/first/preview.svg
~~~

打开生成的 `preview.svg` 查看图面，使用 `drawing.dxf` 继续编辑，核对结果在 `audit.json`。重复运行请换一个新目录。macOS 和 Linux 使用 `.venv/bin/python`。首次安装需要正常的 Python 包源或已准备的离线 wheel。

### 装到助手项目

按需要选择一条。以下命令只写当前项目，不覆盖已有同名技能。

~~~text
python tools/install_skills.py codex --project .
python tools/install_skills.py claude --project .
~~~

可加入 `--skill plan` 或 `--skill draw` 单独安装。提示助手使用上面创建的 Python 环境，工作路径以实际安装位置为准。详见[项目级和用户级安装](docs/SETUP.md)。

> 使用 cad-plan-2d 和 cad-draw-2d，按 CN-M 处理我提供的孔板尺寸。先列基准、孔径和孔距依据。用毫米按实尺画 DXF，回读实际尺寸和图面文字。没有授权的公差留空，另外列出需要我决定的地方。

## 本次修复

- [轮廓完整性检查](cad-draw-2d/references/outline.md)区分文件一致和独立几何证据。STEP 剖视在导出前、重开后核对可见边。基础任务可提供独立轮廓，缺证时明确标为未验证。

- 按图元标识和回读句柄逐条核对尺寸。实测值、显示文字、几何块及倍率分别检查，能发现单纯改字或互换两条文字。
- 分层表保留独立 CONFIG 列，按原始输入逐格复核，同一张表跨页保留列结构。
- 自动处理含中文和空格的本地临时目录。增加安装、依赖检测和可复现样例。

![装配台架与含配置列的装配明细表](docs/images/assembly.png)

同名支座分别使用 Default 和 Rev-B。查看[明细续页](docs/images/continuation.png)、[旋转剖](docs/images/aligned.png)及[六组改错验证](docs/VERIFICATION.md)。图片取自本项目自建 STEP 的 AutoCAD 打印输出，可用 [生成程序](examples/generate.py) 重建。

## 交付边界

高级图纸统一保留 REVIEW。几何选线可能存在多个正确方案，真实公差、功能基准、完整加工尺寸、特殊剖法及装配序号需有来源。脚本可对同源文件做回读检查，无法保证任意陌生 DWG 与模型完全一致。未提供 SolidWorks 插件、三维参数树或双向同步。正式制造或施工前仍需工程复核。

[开源许可](LICENSE) · [来源与标准说明](ATTRIBUTION.md) · [安全与隐私](SECURITY.md) · [参与开发](CONTRIBUTING.md)

基于 [Delancy 的 cad-skills](https://github.com/delancy827/cad-skills) 开发，保留 MIT 许可。仓库包含离线索引与项目规则，不附标准原文、第三方 CAD 安装程序、商业教学图纸或编译后的插件。

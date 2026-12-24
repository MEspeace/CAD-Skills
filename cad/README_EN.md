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

**1.6.3 Local · Unpublished**　[简体中文](README.md) · English　|　[Setup](docs/SETUP.md)　[Verification](docs/VERIFICATION.md)　[Changelog](CHANGELOG.md)

[Mechanical parts and independent section verification](cad-draw-2d/references/review156.md) · [Run 1.5.6](cad-draw-2d/references/run156.md)

[Machining, membrane, anchorage and service checks](cad-draw-2d/references/coord154.md) · [1.5.4 实测 / Evidence](docs/REVIEW154.md)

[Bores, common material and junction details](cad-draw-2d/references/measured153.md) · [1.5.3 实测 / Evidence](docs/MEASURED153.md)

[Process, section and building views](cad-draw-2d/references/detailed152.md) · [1.5.2 evidence and limits](docs/DETAILED152.md)

[Detailed drafting](cad-draw-2d/references/production.md) · [1.5.1 evaluation](docs/PRODUCTION.md)

[Automated drafting and edge checks](cad-draw-2d/references/drafting.md) · [1.5.0 evaluation](docs/DRAFTING.md)

[Single-sheet inference](cad-draw-2d/references/single.md) · [1.4.7 trials and limits](docs/SINGLE.md)

[Partial recovery](cad-draw-2d/references/partial.md) · [1.4.6 trials with and without a second damaged sheet](docs/PARTIAL.md)

[Empty detail and section recovery](cad-draw-2d/references/intent.md) · [1.4.5 trials and limits](docs/INTENT.md)

[On-demand raw models](cad-draw-2d/references/raw.md) · [New trials and limits](docs/RAW.md)

[1.4.3 Unlinked drawings and curves](cad-draw-2d/references/unlinked.md) · [New trials and limits](docs/UNLINKED.md)

1.4.2 baseline · [3D references and repair](cad-draw-2d/references/repair.md) · [14 new test cases and limits](docs/REPAIR.md). Local build with IFC horizontal and vertical sections, bidirectional STEP and IFC edge checks, managed straight-line repair and DWG reopen checks. Older verification records describe 1.4.1.

Two independent skills for planning and drafting editable 2D drawings. One records standards, views and design evidence. The other draws and reopens files to check dimensions and parts lists. Use them with Codex, Claude Code, or any assistant that can read Markdown and run local scripts. The scripts have no model API dependency.

![Offset section of an original flanged housing, plotted from AutoCAD](docs/images/offset.png)

*The housing measures 150.25 × 90 mm in plan. The left view carries dimensions, feature controls and the cutting path. The right view shows the offset section. Tolerances are synthetic test values.*

## Choose a workflow

| Directory | Use it for | Requirements |
|---|---|---|
| [cad-plan-2d](cad-plan-2d/SKILL.md) | Identify applicable standards, units, projections, revisions and open questions | Markdown, with optional standard-library Python preflight |
| [cad-draw-2d](cad-draw-2d/SKILL.md) | Turn a JSON job into DXF, verify dimensions and layers, render SVG | Basic Python environment |
| [Advanced drawing workflow](cad-draw-2d/references/manual.en.md) | Propose STEP sections, add native tolerance frames and hierarchical parts lists, reopen DWG and plot | Advanced Python environment. Native output also requires Windows and AutoCAD 2024 |

The [14 detailed bilingual cards](cad-plan-2d/references/index.md) cover mechanical and architectural work for China, ISO, European EN, Germany, the UK, the US and Japan. Native tolerance frame and parts list tests cover **CN-M, millimetres and landscape A3**. EN-A, DE-A and UK-A require project-specific edition review. See the [English profile guide](cad-plan-2d/references/guide.en.md) and the [28-sheet regional drawing test](docs/REGIONS.md).

## First drawing

Run from the extracted repository root. Python 3.12 is recommended. Planning alone needs no drawing environment.

~~~powershell
python tools/setup_env.py
.\.venv\Scripts\python.exe tools/doctor.py basic
.\.venv\Scripts\python.exe cad-draw-2d/scripts/cad.py cad-draw-2d/assets/part.json --out artifacts/first
.\.venv\Scripts\python.exe cad-draw-2d/scripts/preview.py artifacts/first/drawing.dxf artifacts/first/preview.svg
~~~

Open `preview.svg`, edit `drawing.dxf` and inspect `audit.json`. Choose a fresh destination for every run. Use `.venv/bin/python` on Linux and macOS. Initial installation uses a Python package index or prepared local wheels.

### Install into an assistant project

Choose the command for your host. These commands target the current project and refuse to overwrite an existing skill.

~~~text
python tools/install_skills.py codex --project .
python tools/install_skills.py claude --project .
~~~

Add `--skill plan` or `--skill draw` to install just one. Tell your assistant to use the Python environment created above and resolve paths from the installed skill directory. See [project and user installation](docs/SETUP.md).

> Use cad-plan-2d and cad-draw-2d with CN-M for my hole plate. Record the datums and sources of hole sizes and spacing. Draw at actual size in millimetres, then verify the geometry and displayed dimensions. Leave unsupported tolerances blank and list the decisions I need to make.

## What changed

- [Independent outline checks](cad-draw-2d/references/outline.md) compare visible STEP edges before export and after reopening. Basic drawings can carry independent references. Unwitnessed geometry remains unverified.

- Match dimensions by stable entity ID and reopened handle. Check the numeric measurement, displayed number, dimension block and scale independently. A stale label or a pair of swapped labels is detectable.
- Preserve a separate CONFIG column throughout a hierarchical parts list. Compare cells against the supplied source rows, including continuation sheets.
- Support local paths containing Chinese characters and spaces. Add dependency checks, installers and reproducible examples.

![Bench assembly and a parts list with separate configuration fields](docs/images/assembly.png)

Two supports share a part name and use Default and Rev-B configurations. See the [continuation page](docs/images/continuation.png), [aligned section](docs/images/aligned.png) and [six injected-error cases](docs/VERIFICATION.md). These are plots from original fixtures built by the [sample generator](examples/generate.py).

## Review boundary

Advanced drawings retain REVIEW status. Cutting paths may be ambiguous. Functional datums, approved tolerances, full manufacturing dimensions, special section conventions and balloon associations need evidence. Verification covers generated entities and supported fields. Arbitrary unrelated DWGs still require interpretation. The package does not include a SolidWorks add-in, a parametric feature tree or two-way synchronization. Seek engineering approval before production or construction.

[License](LICENSE) · [Attribution and standards](ATTRIBUTION.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

Derived from [Delancy's cad-skills](https://github.com/delancy827/cad-skills) under MIT. Offline indexes and project guidance are included. Standards texts, third-party software, commercial tutorial drawings and compiled plug-ins are excluded.

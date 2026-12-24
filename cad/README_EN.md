# CAD Skills 1.8.2 · Planning and drawing

[中文](README.md) · [Review workflow](cad-draw-2d/references/review181.md) · [Projection and recovery](cad-draw-2d/references/review182.md) · [Changes](CHANGELOG.md)

Choose a profile, supply the design inputs, then build and reopen the drawing. **Program checks and AI review are active by default.** The assistant checks the evidence in `visual.json`. When running scripts alone, `PENDING` means the reviewer has yet to return answers. Add `--human-review` for a checklist.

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

Run from the `cad` directory of this repository. Python 3.12 is recommended. Planning alone needs no drawing environment.

~~~powershell
python tools/setup_env.py
.\.venv\Scripts\python.exe tools/doctor.py basic
.\.venv\Scripts\python.exe cad-draw-2d/scripts/cad.py cad-draw-2d/assets/part.json --out artifacts/first
.\.venv\Scripts\python.exe cad-draw-2d/scripts/preview.py artifacts/first/drawing.dxf artifacts/first/preview.svg
~~~

Open `preview.svg`, edit `drawing.dxf` and inspect `audit.json`. Choose a fresh destination for every run. Use `.venv/bin/python` on Linux and macOS. Initial installation uses a Python package index or prepared local wheels.

### Install the portable skills

These commands install the planning and drawing skills. For cross-application review, keep the complete repository with `shared`.

Choose the command for your host. These commands target the current project and refuse to overwrite an existing skill.

~~~text
python tools/install_skills.py codex --project .
python tools/install_skills.py claude --project .
~~~

Add `--skill plan` or `--skill draw` to install just one. Tell your assistant to use the Python environment created above and resolve paths from the installed skill directory. See [project and user installation](docs/SETUP.md).

> Use cad-plan-2d and cad-draw-2d with CN-M for my hole plate. Record the datums and sources of hole sizes and spacing. Draw at actual size in millimetres, then verify the geometry and displayed dimensions. Leave unsupported tolerances blank and list the decisions I need to make.

## Drawing checks

- [Independent outline checks](cad-draw-2d/references/outline.md) compare visible STEP edges before export and after reopening. Basic drawings can carry independent references. Unwitnessed geometry remains unverified.

- Match dimensions by stable entity ID and reopened handle. Check the numeric measurement, displayed number, dimension block and scale independently. A stale label or a pair of swapped labels is detectable.
- Preserve a separate CONFIG column throughout a hierarchical parts list. Compare cells against the supplied source rows, including continuation sheets.
- Support local paths containing Chinese characters and spaces. Add dependency checks, installers and reproducible examples.

![Bench assembly and a parts list with separate configuration fields](docs/images/assembly.png)

Two supports share a part name and use Default and Rev-B configurations. See the [continuation page](docs/images/continuation.png), [aligned section](docs/images/aligned.png) and [six injected-error cases](docs/VERIFICATION.md). These are plots from original fixtures built by the [sample generator](examples/generate.py).

### Reference material

- [Sheet and title block settings](cad-draw-2d/references/startup171.md)
- [Model, brief and drawing checks](cad-draw-2d/references/triangle170.md)
- [Matching unfamiliar drawings](cad-draw-2d/references/unlinked.md)
- [MCP tool discovery](cad-draw-2d/references/mcp180.md)

The project brief determines tolerances, functional datums, manufacturing dimensions and assembly identifiers. For unfamiliar DWGs, check the matched views and any remaining gaps in coverage.

<details>
<summary>More topics</summary>

- [预设 / Preset](cad-draw-2d/references/startup171.json)
- [图纸目录 / Sheet register](cad-draw-2d/references/project171.json)
- [原文校核 / Original brief](cad-draw-2d/references/intent170.md)
- [图模校核 / Projection audit](cad-draw-2d/references/projection170.md)
- [1.6.3 斜向选视 / Inclined views](cad-draw-2d/references/inclined163.md)
- [原面防漏 / Coverage](cad-draw-2d/references/coverage163.md)
- [斜槽与凸台 / Slots and bosses](cad-draw-2d/references/shape163.md)
- [1.6.2 多向孔位 / Hole locations](cad-draw-2d/references/bore162.md)
- [跨页标注 / Dimension ownership](cad-draw-2d/references/ownership162.md)
- [工序与装夹 / Operation drawings](cad-draw-2d/references/process162.md)
- [1.6.1 选图与原生尺寸 / View selection](cad-draw-2d/references/expression161.md)
- [尺寸链 / Dimension chains](cad-draw-2d/references/chain161.md)
- [文字出图 / Plate inputs](cad-draw-2d/references/brief161.md)
- [技术要求 / Technical notes](cad-draw-2d/references/requirements161.md)
- [1.6.0 孔段与加工尺寸 / Machining coordinates](cad-draw-2d/references/production160.md)
- [逐面补证 / Surface evidence](cad-draw-2d/references/size160.md)
- [共切轮廓 / Tangent outlines](cad-draw-2d/references/gap160.md)
- [1.5.9 多区域排版 / Multiple details](cad-draw-2d/references/multi159.md)
- [加工尺寸 / Machining evidence](cad-draw-2d/references/size159.md)
- [长轴断裂 / Broken shafts](cad-draw-2d/references/shaft159.md)
- [1.5.8 局部剖视、放大与标注 / Indexed detail views and annotation layout](cad-draw-2d/references/local158.md)
- [1.5.7 阶梯剖与独立验收 / Offset sections](cad-draw-2d/references/offset157.md)
- [程序入口 / Commands](cad-draw-2d/references/run157.md)
- [三向尺寸与曲面 / Feature evidence](cad-draw-2d/references/size157.md)
- [Mechanical parts and independent section verification](cad-draw-2d/references/review156.md)
- [Run 1.5.6](cad-draw-2d/references/run156.md)
- [Machining, membrane, anchorage and service checks](cad-draw-2d/references/coord154.md)
- [Bores, common material and junction details](cad-draw-2d/references/measured153.md)
- [Process, section and building views](cad-draw-2d/references/detailed152.md)
- [Detailed drafting](cad-draw-2d/references/production.md)
- [Automated drafting and edge checks](cad-draw-2d/references/drafting.md)
- [Single-sheet inference](cad-draw-2d/references/single.md)
- [Partial recovery](cad-draw-2d/references/partial.md)
- [Empty detail and section recovery](cad-draw-2d/references/intent.md)
- [On-demand raw models](cad-draw-2d/references/raw.md)
- [3D references and repair](cad-draw-2d/references/repair.md)

</details>

[License](LICENSE) · [Attribution and standards](ATTRIBUTION.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

Derived from [Delancy's cad-skills](https://github.com/delancy827/cad-skills) under MIT. Offline indexes and project guidance are included. Standards texts, third-party software, commercial tutorial drawings and compiled plug-ins are excluded.

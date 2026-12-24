# CAD Skills · 1.8.3 Preview

[中文](README.md) · [Download ZIP](https://github.com/MEspeace/CAD-Skills/archive/refs/heads/main.zip) · [Installation guide](docs/INSTALL_EN.md) · [Validation notes](reports/1.8.3.md) · [Documentation](docs/README.md) · [All reports](reports/README.md)

Describe a part in **Codex or Claude Code**, supply a STEP model, or open an existing drawing. Six skills turn those inputs into drafting instructions, call the local CAD tools and check the saved files against the design inputs.

## Start on Windows

1. [Download the source ZIP](https://github.com/MEspeace/CAD-Skills/archive/refs/heads/main.zip) and extract it into a short local path on Windows x64.
2. Double-click **`Install.cmd`**. Both clients receive six entries. They share one Python environment and one engineering Token engine. For existing skills, press `Y` to back up and migrate or `N` to cancel.
3. Open a new assistant session and try this request.

> Use cad-draw-2d to draw the bundled plate in a new folder. Reopen the DXF, verify the bore diameter and overall dimensions, and list anything that still needs evidence.

The plate measures 140 × 88 mm and has a Ø34 mm center bore. Expect the DXF readback to succeed. Model and print checks remain on hold because this sample provides only 2D data.

The installer finds compatible CAD software and compiles the appropriate bridges. You can also install for [one client or a single project](docs/INSTALL_EN.md#clients), or [prepare an offline kit](docs/INSTALL_EN.md#offline). DXF, STEP and the review engine work without running either commercial application.

## Draw a flange on one A3 sheet

[Follow the worked example](docs/FLANGE_EN.md) · [Input](examples/flange-cn.txt) · [Sheet script](examples/flange_a3.py)

Build an editable SolidWorks part from eight inputs. Place the axial section and end view in first-angle projection, then check the DWG and its A3 print. The guide includes a prompt, commands and recorded results.

[![A3 flange drawing with axial section, end view and Chinese title block](docs/flange-a3.png)](docs/FLANGE_EN.md)

## Pick the input you have

| Starting point | Example request | Output |
|---|---|---|
| Brief or dimensions | “Create an editable adapter plate and an A3 drawing.” | Structured dimensions, native features for supported parts and projected views |
| STEP or native model | “Choose sections, enlarge the dense area and check hidden edges.” | Views, dimensions and a plot review |
| Unfamiliar DWG | “Locate missing strokes and overridden dimensions. Show the evidence first.” | Findings and a proposed repair on a separate copy |
| Model and drawing | “Check bore positions, curves, line visibility and annotations.” | Differences by entity and view, program findings and AI observations |

![Native AutoCAD plot with an offset section](cad/docs/images/offset.png)

*Offset section of an original flanged housing. Tolerances in this fixture exercise annotation handling.*

## Six skills, one workflow

| Skill | Role |
|---|---|
| [cad-plan-2d](cad/cad-plan-2d/SKILL.md) | Set standards, units, sheets, lines and title blocks |
| [cad-designer](cad/cad-designer/SKILL.md) | Choose datums, dimension chains, sections and details |
| [cad-draw-2d](cad/cad-draw-2d/SKILL.md) | Draw editable geometry and read back the results |
| [cad-automation](cad/cad-automation/SKILL.md) | Create, reopen and plot DWG files with AutoCAD |
| [sw-designer](sw/sw-designer/SKILL.md) | Specify editable features, parameters and assembly motion |
| [solidworks-automation](sw/solidworks-automation/SKILL.md) | Build and validate native parts, assemblies and drawings |

The [14 bilingual profiles](cad/cad-plan-2d/references/index.md) cover mechanical and architectural drafting for China, ISO, European EN, Germany, the UK, the US and Japan. The review engine retains original units and normalizes length to millimeters.

## Why check the plotted sheet?

The camshaft on the left used the right hidden-line layer, but short segments kept restarting the dashes. The AI reviewer noticed what looked like a solid arc. The revised drawing preserves dash continuity and the checker now examines printed gaps.

| First plot | Corrected plot |
|---|---|
| ![A hidden curve appears as a solid line](docs/cam-before.png) | ![Visible gaps in the hidden curve](docs/cam-after.png) |

**Program checks and AI review are on by default. Human checklists are optional.** [Engineering Tokens](shared/README.md) link each task to its source revision. A standalone script records `PENDING` until an AI returns observations. External transfers and changes to repair copies require separate authorization.

## Validation

The [installation tests](reports/1.8.3.md) cover client discovery, offline setup, compilation and rollback. In the [drawing trials](reports/1.8.2.md), 36 DWG files contained 24 deliberate edits. All were detected. Nine of twelve repaired sheets passed the full check. Three remained on hold because ten hidden paths were difficult to see. The SolidWorks tests yielded 53 fully defined sketches and 20 assembly mates.

[Drafting](cad/README_EN.md) · [SolidWorks](sw/README.md) · [Review commands](cad/cad-draw-2d/references/review181.md) · [Changes](CHANGELOG.md)

## Credits

[MEspeace](https://github.com/MEspeace) leads the project and defines the engineering requirements. Claude contributed to algorithm reviews, visual inspection, installer design and documentation. Codex implemented the tools, integrated native workflows and ran the tests.

Based on [Delancy's cad-skills](https://github.com/delancy827/cad-skills). [Attribution](cad/ATTRIBUTION.md) · [CAD license](cad/LICENSE) · [SolidWorks automation license](sw/solidworks-automation/LICENSE) · [Design skill license](sw/sw-designer/LICENSE) · [Contributing](cad/CONTRIBUTING.md)

# CAD Skills · 1.8.3 Preview

[中文](README.md) · **[Download ZIP for Windows](https://github.com/MEspeace/CAD-Skills/archive/refs/heads/main.zip)** · [Setup](docs/INSTALL_EN.md)

Use **Codex or Claude Code** to turn dimensions, STEP files or old drawings into editable DXF/DWG sheets or SolidWorks parts, then reopen them to check dimensions, missing lines and plots.

<a id="draw-a-flange-on-one-a3-sheet"></a>
<p align="center">
  <a href="docs/FLANGE_EN.md"><img src="docs/flange-a3.png" width="460" alt="A3 flange drawing with an axial section and end view. Open the tutorial"></a><br>
  <a href="docs/FLANGE_EN.md">Draw a flange on one A3 sheet</a>
</p>

## Software requirements

| Tested setup | What you can do |
|---|---|
| Windows x64 + Python | Create DXFs, read STEP and check geometry |
| Add AutoCAD (2024) | Reopen and plot DWGs, repair authorized copies |
| Add SolidWorks (2025) | Build editable parts, assemblies and drawings |

Install and sign in to Codex or Claude Code. Setup can install Python and its dependencies. You supply the commercial software and licenses you need.

<a id="start-on-windows"></a>
## Install and draw your first part

1. [Download the ZIP](https://github.com/MEspeace/CAD-Skills/archive/refs/heads/main.zip) and select **Extract All**.
2. Double-click **`Install.cmd`**. By default, both clients get all six skills. If a skill already exists, press `Y` to back it up and migrate, or `N` to cancel.
3. Restart your assistant, open a new session and try this request.

> Draw the sample plate as a DXF in a new folder. Reopen it, check the center bore and overall dimensions, and tell me which checks still need evidence.

Expect an overall size of 140 × 88 mm and a Ø34 mm center bore. `ROUNDTRIP_OK` means the file passed the readback check. A check marked `HOLD` still lacks evidence or has an unresolved issue. For example, the plate sample has no 3D model to compare against. `PENDING` means the AI reviewer has yet to return its findings.

[Install for one client or project](docs/INSTALL_EN.md#clients) · [Prepare an offline kit](docs/INSTALL_EN.md#offline)

## Pick the input you have

| Starting point | Example request | What you get |
|---|---|---|
| Brief or dimensions | Model this adapter plate and give me an A3 drawing to Chinese drafting standards. | A dimension list, supported native features and projected views |
| STEP or SolidWorks model | Choose a section, enlarge the crowded holes and check for missing edges. | Views, sections, dimensions and a plot check |
| Unfamiliar DWG | Find missing or duplicate lines and overridden dimensions. Show me the evidence first. | Locations, evidence and a proposed repair |
| Model and drawing | Check bore locations, curves, hidden edges and callouts. Rank discrepancies by risk. | Differences by view and entity, program results and AI findings |

For mechanical work, establish the 3D geometry before projecting views. With a drawing alone, the assistant uses known dimensions, sections and geometry to suggest possible interpretations. Originals stay read-only. Sharing files externally and writing a repaired copy each require permission.

<a id="six-skills-one-workflow"></a>
## What the six skills do

| Skill | Role |
|---|---|
| [cad-plan-2d](cad/cad-plan-2d/SKILL.md) | Set the regional profile, units, sheet size, line types and title block |
| [cad-designer](cad/cad-designer/SKILL.md) | Choose datums, dimension chains, cutting planes and detail views |
| [cad-draw-2d](cad/cad-draw-2d/SKILL.md) | Create editable drawings and read back geometry and dimensions |
| [cad-automation](cad/cad-automation/SKILL.md) | Reopen and plot DWGs in AutoCAD and verify repaired copies |
| [sw-designer](sw/sw-designer/SKILL.md) | Plan the feature tree, driving dimensions and assembly motion |
| [solidworks-automation](sw/solidworks-automation/SKILL.md) | Build native parts, assemblies and drawings, then verify changes after a rebuild |

The [14 bilingual profiles](cad/cad-plan-2d/references/index.md) cover mechanical and architectural drafting for China, ISO, European EN, Germany, the UK, the US and Japan. Length checks use millimeters and retain the original values and units.

## Why check the plotted sheet?

On the first plot, a hidden curve on the camshaft looked solid. The dash pattern restarted at every short segment, leaving no visible gaps. The first program check missed it. Claude spotted it on the plot. The revised drawing carries the dash pattern across segments, and the program now checks the printed gaps.

| First plot | After redrawing |
|---|---|
| ![The hidden curve looks solid](docs/cam-before.png) | ![Gaps are visible along the curve](docs/cam-after.png) |

[Engineering Tokens](shared/README.md) are records that link drawing entities and dimensions to their source files and revisions. They are unrelated to the tokens used for AI billing. The program checks these records, then the AI reviews the printed regions and dimensions. Both checks run by default. Ask for a human review checklist if you need one.

<a id="validation"></a>
## Test results and limitations

The [1.8.2 drawing trial](reports/1.8.2.md) covered **36 DWGs**. Testers introduced **2 errors each** into **12 drawings** and kept **24 drawings** as controls.

- The program found all **24 injected errors**. The AI flagged every altered drawing. That result does not establish that the AI independently found every error.
- Repaired copies of 9 drawings passed reinspection. On the remaining 3 drawings, 10 hidden lines were still hard to distinguish in the main views. The program rolled back those repairs, kept the alerts and produced enlarged details. The final AI review missed those 10 lines.
- Existing print legibility issues put 6 of the 24 controls on hold. The geometry and text checks raised no additional alerts.

The [SolidWorks trials](reports/tree-1.8.2.md) produced 53 fully defined sketches and restored 20 mates across two assemblies. The [1.8.3 installation tests](reports/1.8.3.md) covered both clients, offline setup, native compilation and rollback.

### Limitations

- Outputs are for review. An engineer must check and sign off on the work. Supply the material, tolerances and surface requirements.
- STEP reconstruction supports selected geometries. It cannot recover the original design history.
- [Tests of native feature control frames and assembly parts lists](cad/README_EN.md) covered CN-M, millimeters and landscape A3 sheets.
- For the EN-A, DE-A and UK-A architectural profiles, confirm which editions of the standards apply to the project.

## Documentation

[Documentation index](docs/README.md) · [Flange dimensions](examples/flange-cn.txt) · [Drawing script](examples/flange_a3.py)

[Drafting and architecture](cad/README_EN.md) · [SolidWorks](sw/README.md) · [Review commands](cad/cad-draw-2d/references/review181.md) · [All reports](reports/README.md) · [Changes](CHANGELOG.md)

<a id="contributors"></a>
## Development

**[mespeace](https://github.com/MEspeace)** develops CAD Skills with assistance from **Claude** and **Codex**.

[Delancy attribution and licensing](cad/ATTRIBUTION.md) · [CAD license](cad/LICENSE) · [SolidWorks automation license](sw/solidworks-automation/LICENSE) · [Design skill license](sw/sw-designer/LICENSE) · [Contributing](cad/CONTRIBUTING.md)

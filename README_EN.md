# CAD Skills

**Tell the AI what part you need. It draws it, models it and checks the result.**

CAD Skills works inside Codex or Claude Code. Describe the dimensions in plain language, and it runs AutoCAD and SolidWorks on your computer. The drawings and models are ordinary files, so you can keep editing them yourself.

**[Download for Windows](https://github.com/MEspeace/CAD-Skills/archive/refs/heads/main.zip)** · [Installation guide](docs/INSTALL_EN.md) · [中文](README.md) · 1.8.3 Preview

<a id="draw-a-flange-on-one-a3-sheet"></a>
## You say this

> Make a flange and an A3 part drawing in Chinese. The disc is 140 across and 16 thick, with a raised hub 76 across and 12 high. Put a 40 hole through the center and six evenly spaced 12 holes on a 110 circle.

## It draws this

[![A3 flange drawing with a section view on the left, an end view on the right and a Chinese title block](docs/flange-a3.png)](docs/FLANGE_EN.md)

You also get the SolidWorks part and a PDF. The request above is shortened. The [tutorial](docs/FLANGE_EN.md) has the full prompt and every step.

<a id="pick-the-input-you-have"></a>
## What else it can do

| You have | You can say |
|---|---|
| Only dimensions | “Draw this plate to Chinese standards. Give me the part and an A3 drawing.” |
| A 3D model | “Make a drawing of this model. Enlarge the areas where the holes are crowded.” |
| An old drawing | “Are any lines missing? Has anyone changed the dimensions? Don't touch the original.” |
| A drawing and its model | “Compare the two. Where do they differ?” |

It also supports international (ISO), European, German, British, US and Japanese drawing rules, for both mechanical and architectural work. That makes [14 sets](cad/cad-plan-2d/references/index.md) in all.

<a id="why-check-the-plotted-sheet"></a>
## It checks its own work

Some mistakes only show up in print. In the part below, the curve at the lower right sits behind other material, so it should be dashed. The first print showed it as a solid line. The AI noticed this on the printed sheet, and the part was redrawn.

| First print | Redrawn |
|---|---|
| ![The curve printed as a solid line](docs/cam-before.png) | ![The curve now shows as dashed](docs/cam-after.png) |

After each drawing, a program checks the dimensions and lines, then the AI looks over the sheet. Anything it can't confirm is marked `HOLD`, with a note on what information is missing.

Your original drawing is never changed. If something needs fixing, it asks you first and edits a copy.

<a id="software-requirements"></a><a id="start-on-windows"></a>
## Install

You need a 64-bit Windows computer with Codex or Claude Code installed and signed in.

1. [Download the ZIP](https://github.com/MEspeace/CAD-Skills/archive/refs/heads/main.zip) and extract everything.
2. Double-click **`Install.cmd`** and wait for it to finish. If it says a skill already exists, press `Y` to back up the old one and continue.
3. Reopen Codex or Claude Code, start a new chat and try this:

> Draw the built-in sample plate and save it in a new folder. Then reopen it and tell me the center hole diameter and overall size.

If it answers 140 × 88 mm overall with a 34 mm center hole, the installation works.

**Do I need AutoCAD and SolidWorks?** That depends on what you want to do:

| Task | Software you need |
|---|---|
| Draw DXF files and read STEP models | Nothing extra |
| Create, print and edit DWG drawings | AutoCAD, tested with 2024 |
| Build editable 3D parts and assemblies | SolidWorks, tested with 2025 |

[Install for one assistant only](docs/INSTALL_EN.md#clients) · [Install without internet](docs/INSTALL_EN.md#offline) · [Update or go back a version](docs/INSTALL_EN.md)

<a id="validation"></a><a id="test-results-and-limitations"></a>
## How accurate is it?

We put 2 deliberate mistakes into each of 12 drawings, and the program found all 24. It then repaired 9 of the drawings successfully. On the other 3, some dashed lines were still hard to see in print, so it undid the repair and flagged them for a person to check. Of 24 comparison drawings with no added mistakes, 6 were also flagged because some lines might be hard to read in print. [Test record](reports/1.8.2.md)

Before you use it:

- **An engineer must check every drawing before it goes to production.**
- You supply the material, tolerances and surface requirements. It won't make them up.
- Turning a STEP model into an editable part works for some shapes only.
- Tolerance frames and parts lists have only been tested on landscape A3 sheets with the Chinese mechanical rules.
- For European, German and British architectural drawings, confirm that the edition of the standard matches your project.

## More

[All documentation](docs/README.md) · [2D drafting](cad/README_EN.md) · [SolidWorks](sw/README.md) · [Checking drawings](cad/cad-draw-2d/references/review181.md) · [Test reports](reports/README.md) · [Changes](CHANGELOG.md)

<a id="six-skills-one-workflow"></a>
<details>
<summary>The six skills inside</summary>

You don't need to remember the names. Just say what you want done.

| Skill | What it does |
|---|---|
| [cad-plan-2d](cad/cad-plan-2d/SKILL.md) | Picks the drawing standard, sheet size and units |
| [cad-designer](cad/cad-designer/SKILL.md) | Decides which views to draw and how to dimension them |
| [cad-draw-2d](cad/cad-draw-2d/SKILL.md) | Draws in 2D and checks the result |
| [cad-automation](cad/cad-automation/SKILL.md) | Runs AutoCAD |
| [sw-designer](sw/sw-designer/SKILL.md) | Plans how to build the 3D part and which dimensions can change |
| [solidworks-automation](sw/solidworks-automation/SKILL.md) | Runs SolidWorks |

</details>

<a id="contributors"></a>
## About

Developed by **[mespeace](https://github.com/MEspeace)** with assistance from **Claude** and **Codex**.

[Attribution and licensing](cad/ATTRIBUTION.md) · [CAD license](cad/LICENSE) · [SolidWorks automation license](sw/solidworks-automation/LICENSE) · [Design skill license](sw/sw-designer/LICENSE) · [Contributing](cad/CONTRIBUTING.md)

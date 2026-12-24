# CAD Skills 1.8.3 · AutoCAD and 2D drafting

[中文](README.md) · [Review workflow](cad-draw-2d/references/review181.md) · [Projection and recovery](cad-draw-2d/references/review182.md) · [Portable setup](docs/SETUP.md)

Double-click `Install.cmd` in the repository root. Tell your assistant what to draw, which model or drawing to use and what files to return. The CAD skills plan views, lay out sheets, draw and read back the result. Native DWG work requires a compatible AutoCAD installation.

![Offset section of an original flanged housing, plotted from AutoCAD](docs/images/offset.png)

*The left view shows the dimensions, feature control frames and cutting path. The offset section is on the right. The tolerances are test values.*

## Choose a workflow

| Directory | Use it for | Requirements |
|---|---|---|
| [cad-plan-2d](cad-plan-2d/SKILL.md) | Identify applicable standards, units, projections, revisions and open questions | Markdown, with optional standard-library Python preflight |
| [cad-designer](cad-designer/SKILL.md) | Select views, sections, details and dimension chains | Project inputs |
| [cad-automation](cad-automation/SKILL.md) | Reopen native files and verify DWG content | AutoCAD and compiled bridge |
| [cad-draw-2d](cad-draw-2d/SKILL.md) | Turn a JSON job into DXF, verify dimensions and layers, render SVG | Basic Python environment |
| [Advanced drawing workflow](cad-draw-2d/references/manual.en.md) | Propose STEP sections, add native tolerance frames and hierarchical parts lists, reopen DWG and plot | Advanced Python environment. Native output also requires Windows and AutoCAD 2024 |

The [14 bilingual profiles](cad-plan-2d/references/index.md) cover mechanical and architectural work for China, ISO, European EN, Germany, the UK, the US and Japan. Native tolerance frame and parts list tests cover **CN-M, millimetres and landscape A3**. EN-A, DE-A and UK-A require project-specific edition review. See the [English profile guide](cad-plan-2d/references/guide.en.md) and the [regional plot checks](docs/REGIONS.md).

## First drawing

Open a new session and ask the assistant to use `cad-draw-2d` to draw the bundled plate, read it back and report any missing evidence. Expect an overall size of 140 × 88 mm and a Ø34 mm center bore.

```powershell
$run = "$HOME\.agents\skills\cad-draw-2d\run.cmd"
& $run sample "$HOME\plate-01"
& $run preview "$HOME\plate-01\drawing.dxf" "$HOME\plate-01\preview.svg"
```

For Claude Code, use `.claude` in place of `.agents`. The sample generates DXF geometry and a review task list. Use the full native workflow with AutoCAD to check a plotted DWG.

## Drawing checks

- **Are the edges behind each opening visible?** Compare the section with the STEP solid. Check that hatching stops at each bore. Without a model, supply an [independent outline](cad-draw-2d/references/outline.md). `HOLD` marks a check that still needs evidence.
- **Does the dimension match the geometry?** Reopen the drawing and compare the measured value, label and scale. Look for edited text and swapped labels.
- **Do identical part names refer to different configurations?** Match each `CONFIG` entry against the assembly list. Follow the columns onto continuation sheets and check names and quantities.
- **Can you tell hidden lines from visible edges on paper?** Compare the plot with the DWG. Look for lost dash gaps, crossing leaders and obscured text.

![Bench assembly and a parts list with separate configuration fields](docs/images/assembly.png)

Two supports share a part name and use Default and Rev-B configurations. See the [continuation page](docs/images/continuation.png), [aligned section](docs/images/aligned.png) and [injected-error tests](docs/VERIFICATION.md). These are plots from original fixtures built by the [sample generator](examples/generate.py).

### Reference material

- [Sheet and title block settings](cad-draw-2d/references/startup171.md)
- [Model, brief and drawing checks](cad-draw-2d/references/triangle170.md)
- [Matching unfamiliar drawings](cad-draw-2d/references/unlinked.md)
- [MCP tool discovery](cad-draw-2d/references/mcp180.md)

The project brief determines tolerances, functional datums, manufacturing dimensions and assembly identifiers. For unfamiliar DWGs, check the matched views and any remaining gaps in coverage.

<details>
<summary>More topics</summary>

#### Views and sections

- [Set sheet and title block defaults](cad-draw-2d/references/startup171.json)
- [Create a sheet register](cad-draw-2d/references/project171.json)
- [Check projections against the model](cad-draw-2d/references/projection170.md)
- [Select views and native dimensions](cad-draw-2d/references/expression161.md)
- [Choose an inclined view](cad-draw-2d/references/inclined163.md)
- [Show true slot and boss geometry](cad-draw-2d/references/shape163.md)
- [Verify offset sections](cad-draw-2d/references/offset157.md)
- [Run a multi-plane section check](cad-draw-2d/references/run157.md)
- [Check full sections and edges behind the cut](cad-draw-2d/references/review156.md)
- [Draft from a single solid](cad-draw-2d/references/run156.md)
- [Place local sections, details and leaders](cad-draw-2d/references/local158.md)
- [Fit several details on a sheet](cad-draw-2d/references/multi159.md)
- [Use a break in a long shaft](cad-draw-2d/references/shaft159.md)
- [Look for omitted edges](cad-draw-2d/references/drafting.md)

#### Dimensions

- [Start a plate from dimensions](cad-draw-2d/references/brief161.md)
- [Compare dimensions with the brief](cad-draw-2d/references/intent170.md)
- [Choose a dimension chain](cad-draw-2d/references/chain161.md)
- [Locate bores on multiple axes](cad-draw-2d/references/bore162.md)
- [Find repeated dimensions across views and sheets](cad-draw-2d/references/ownership162.md)
- [Find faces still awaiting checks](cad-draw-2d/references/coverage163.md)
- [Check bore segments and machining coordinates](cad-draw-2d/references/production160.md)
- [Trace dimensions to individual faces](cad-draw-2d/references/size160.md)
- [Check the basis for manufacturing dimensions](cad-draw-2d/references/size159.md)
- [Verify dimensions on multiple axes and curved faces](cad-draw-2d/references/size157.md)
- [Check technical requirements](cad-draw-2d/references/requirements161.md)
- [Check operations against the supplied process plan](cad-draw-2d/references/process162.md)

#### Assemblies

- [Check bore axes and overlapping components](cad-draw-2d/references/measured153.md)
- [Plan assembly sections](cad-draw-2d/references/detailed152.md)
- [Check assembly drawing details](cad-draw-2d/references/production.md)

#### Repair existing drawings

- [Assess a single damaged sheet](cad-draw-2d/references/single.md)
- [Recover an empty detail or section](cad-draw-2d/references/intent.md)
- [Match views to a source model](cad-draw-2d/references/raw.md)
- [Check gaps in tangent outlines](cad-draw-2d/references/gap160.md)
- [Verify a repaired copy against a 3D reference](cad-draw-2d/references/repair.md)

#### Architectural drawings

- [Distinguish similar floors and cut heights](cad-draw-2d/references/partial.md)
- [Check waterproofing, anchors and service coordination](cad-draw-2d/references/coord154.md)

</details>

[License](LICENSE) · [Attribution and standards](ATTRIBUTION.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

Offline indexes and project guidance are included. Standards texts, third-party software, commercial tutorial drawings and compiled plug-ins are excluded.

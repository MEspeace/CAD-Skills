# Draw a mechanical flange on one A3 sheet

[Home](../README_EN.md) · [中文](FLANGE.md) · [Install](INSTALL_EN.md) · [Offline CN-M card](../cad/cad-plan-2d/references/profiles-en/CN-M.md)

## What you’ll get

An editable SolidWorks part with a feature tree, a STEP file and a single landscape A3 drawing in DWG and PDF. The linked SolidWorks drawing and projection checks are saved separately for verification.

FL001 is a mechanical flange for training. The brief sets the dimensions. Chinese drafting conventions govern the drawing. A pipe flange series, pressure rating and sealing face would need separate specifications.

## Software requirements

On Windows x64, install and sign in to Codex or Claude Code, then [install CAD Skills](INSTALL_EN.md). You’ll need licensed copies of SolidWorks and AutoCAD, plus the FangSong and ISOCPEUR fonts. Setup can install Python and Poppler for PDF checks.

![A3 drawing from the AutoCAD plot](flange-a3.png)

## 1. Start a new session

> Create an editable SolidWorks model of connecting flange FL001, revision A. Produce one Chinese A3 landscape part drawing in AutoCAD. Use CN-M, first-angle projection, millimetres, a left binding margin and 1:1 scale. Use a Ø140 disk 16 mm thick, a Ø76 boss projecting 12 mm on one side, a Ø40 through bore, and six evenly spaced Ø12 through holes on a Ø110 pitch circle. Viewed from the boss, the first hole is at twelve o’clock. Keep the sketches fully defined and use a circular pattern.
>
> Show the axial section through the top and bottom holes on the left and the aligned end view on the right. Put the generating model's name in the design field. Leave the checker, approval and dates blank. Keep material, tolerances and finish open. Reopen the files, compare rear edges, dimensions and plotted glyphs, and return SLDPRT, STEP, one DWG and one PDF. Keep diagnostic sheets separate.

## 2. Check the model and sheet

- Read the [eight inputs](../examples/flange-cn.txt). Total thickness is 28 mm, hole radius from the centre is 55 mm, and the angular step is 60°. The radial gaps to the rim and boss are 9 and 11 mm. These values alone do not establish strength or fit.
- Open `FL001_A.SLDPRT`. Inspect `Base`, `Hub`, `BoreCut`, `BoltCut` and `BoltCircle`. The example has four fully defined sketches, a circular pattern and two equations. Changing disk thickness should change total height.
- Set A3 at 420 × 297 mm with a 25 mm left margin and 5 mm on the other three sides. Use 0.50/0.25 mm strokes and thin chain lines for axes and the pitch circle. The print embeds FangSong and ISOCPEUR.
- Read the three diameters and two axial dimensions in A-A. Verify all six holes on the end view and the `Ø110` and `6×Ø12` callouts. Use 28 mm as an independent check on the axial chain. Print at actual size, 100%.

## 3. Reproduce from PowerShell

Use the checkout containing this guide and install from the same revision. This workflow needs Windows, compatible AutoCAD and SolidWorks installations, Poppler and both fonts. Save your work and close SolidWorks first. Run from the repository root. For Claude Code replace `.agents` with `.claude` and credit `Claude` as the author if it generated the drawing.

```powershell
$run = "$HOME\.agents\skills\cad-draw-2d\run.cmd"
$job = (Resolve-Path .\examples\flange-cn.txt).Path
$sheet = (Resolve-Path .\examples\flange_a3.py).Path
$out = Join-Path $env:TEMP ("FL001-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $out | Out-Null
& $run studio -Mode plan  -InputPath $job -OutDir "$out\plan"
if ($LASTEXITCODE -ne 0) { throw "Check plan" }
& $run studio -Mode build -InputPath $job -OutDir "$out\run"
$status = Get-Content "$out\run\status.json" -Raw | ConvertFrom-Json
if ($status.stage -ne 'REVIEW') { throw $status.message }
& $run python $sheet "$out\run" "$out\A3" --author Codex
```

The build returns exit code 2 for `REVIEW`. Investigate any `HOLD` before continuing. The final layout script accepts FL001 revision A only. Other parts require their own layout.

| Path under the output folder | Contents |
|---|---|
| `run/models/FL001_A/` | Editable part, associated SolidWorks check drawing, STEP and readback |
| `run/drawings/FL001_A/` | Projection and hole diagnostics |
| `A3/native/sheet.dwg` and `sheet.pdf` | Single A3 part drawing and print |
| `A3/checks.json` and `A3/review/` | Section evidence, engineering tokens and visual checks |

## 4. Interpret the result

The independent reference and STEP solids had zero missing or extra volume. The 456 mm axial-section outline and the end view matched within 0.006 mm. Additional checks covered six rear edges, four hatch regions and seven native dimensions. The trial exposed a section-letter collision, a repeated diameter glyph and split text on rotated annotations. The corrected plot completed six tile and seven dimension reviews.

The [review workflow](../cad/cad-draw-2d/references/review181.md) keeps AI tasks pending until a matching response arrives. The drawing remains a review example. Supply material, tolerances, finish and project approvals before production.

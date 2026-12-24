# Install CAD Skills 1.8.3

[中文](INSTALL.md) · [Overview](../README_EN.md) · [Test record](../reports/1.8.3.md)

## Windows x64

1. [Download the repository ZIP](https://github.com/MEspeace/CAD-Skills/archive/refs/heads/main.zip) and extract the complete folder to a short local path such as `D:\CAD-Skills`.
2. Double-click **`Install.cmd`**. The first online run downloads dependencies. If existing skills are detected, press `Y` to back up and migrate the targeted names or `N` to cancel. Look for `Ready` and `6/6` for each client.
3. Start a new Codex or Claude Code session. Ask it to “run the bundled cad-draw-2d plate example in a new directory, reopen the DXF and check the bore and overall dimensions.”

Install and sign into your chosen assistant separately. The installer registers skills even if the corresponding command-line tool is absent. Setup does not open commercial CAD applications or request an AI key.

<a id="clients"></a>
## Select clients and scope

Run one command from the extracted directory in PowerShell. The default is both clients in your home directory.

```powershell
.\Install.cmd -Client codex
.\Install.cmd -Client claude
.\Install.cmd -Client both
.\Install.cmd -Client both -Project "D:\Work\Pump"
```

For a project install, specify an existing directory and start your assistant there. Both clients share `.cad-skills` in the selected root. The six entry points are registered under [Codex `.agents/skills`](https://learn.chatgpt.com/docs/build-skills) and [Claude Code `.claude/skills`](https://code.claude.com/docs/en/skills). Generated entries contain local paths and carry Git ignore rules.

| Component | What setup does |
|---|---|
| Python | Locates a working 64-bit Python 3.11–3.14 or provisions a SHA-256-verified copy of CPython 3.12.10 from NuGet |
| Libraries | Installs DXF, geometry, STEP and numerical packages into an isolated environment. Attempts IFC on Python 3.12 and retains core capabilities if IFC is unavailable |
| Engineering Tokens | Links drawing entities and dimensions to source files and revisions. Installs the shared library and review scripts with all six skills and checks AI responses locally |
| PDF tools | Probes `pdfinfo`, `pdftotext` and `pdftoppm` and installs a verified Windows Poppler build when missing |
| AutoCAD | Checks the 24.x host series, Core Console and managed libraries. Builds the .NET Framework bridge, tested on AutoCAD 2024 |
| SolidWorks | Checks the host and both Interop libraries. Builds model, assembly, native reader, tree and parameter tools, tested on SolidWorks 2025 |
| Verification | Creates a new DXF, reads four dimensions, checks Engineering Token records and AI review tasks, then registers entries |

Commercial applications, licenses, fonts and company templates come from your organization. Missing applications are skipped. Compilation failures leave the previous active version in place. See [Autodesk runtime compatibility](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-Customization/files/GUID-A6C680F2-DE2E-418A-A182-E4884073338A.htm) for newer .NET hosts.

## Check installation

```powershell
.\Install.cmd -Action check
$run = "$HOME\.agents\skills\cad-draw-2d\run.cmd"
& $run status
& $run sample "$HOME\cad-first-plate"
& $run preview "$HOME\cad-first-plate\drawing.dxf" "$HOME\cad-first-plate\preview.svg"
```

For Claude Code only, use `.claude` instead of `.agents` and add `-Client claude` to the check command. For a project, use its root instead of `$HOME` and supply the same `-Project` path to setup. Use a fresh directory for each drawing.

The expected plate measures 140 × 88 mm with a Ø34 mm central bore. `ROUNDTRIP_OK` in `audit.json` confirms file readback. The assistant inspects `review181/visual.json`. A standalone run stays `PENDING` until AI review results arrive. Checks without model, brief or print evidence can remain on `HOLD`. See the [review guide](../cad/cad-draw-2d/references/review181.md) for authorization and optional human checklists.

```powershell
& $run review --help
& $run review reopen --dwg "D:\Work\part.dwg" --out "D:\Work\check-01"
& $run tree -Source "D:\Work\plate.step" -Name Plate -Profile CN-M -Projection first -OutDir "D:\Work\tree-01"
```

The last two commands use the corresponding native application. Replace the example paths with your own. Save your work and close existing SolidWorks sessions before a tree reconstruction.

## Update and roll back

Run the new version of `Install.cmd` in the same scope. Unchanged installations reuse the current runtime. Updates build and validate a separate version before switching the entries. Setup recovers an interrupted transaction on the next launch.

```powershell
.\Install.cmd -Client both -Migrate
.\Install.cmd -Action rollback
```

`-Migrate` backs up and replaces the targeted names, including matching legacy user entries in `.codex/skills`. Rollback reverses the latest changed transaction for the entire installation root. For a first install, this removes the new registrations and restores any previous entries. Local edits to a managed entry stop a rollback before replacement. Older runtimes stay available for existing sessions.

<a id="offline"></a>
## Prepare an offline machine

On a connected Windows x64 machine, use a new output folder.

```powershell
.\Install.cmd -Action prepare -Wheelhouse "D:\CAD-Offline"
```

Copy the extracted source tree and the complete `CAD-Offline` folder to the offline machine. Run the following from the extracted source folder.

```powershell
.\Install.cmd -Offline -PortablePython -Wheelhouse "D:\CAD-Offline"
```

Alternatively, place the dependency folder next to `Install.cmd` under the name `offline`. Double-clicking the installer automatically detects `offline/packages.json` and uses those local files.

The package contains CPython, Poppler, Python wheels and a checksum manifest. Sources include [Python NuGet](https://www.nuget.org/packages/python/3.12.10), [Poppler Windows](https://github.com/oschwartz10612/poppler-windows/releases/tag/v26.09.0-0) and the configured Python package index.

## Overrides

| Need | Option |
|---|---|
| Pick an interpreter | `-Python "D:\Python312\python.exe"` |
| Use a private interpreter | `-PortablePython` |
| Select AutoCAD | `-AutoCAD "C:\Program Files\Autodesk\AutoCAD 2024"` |
| Select SolidWorks | `-SolidWorks "D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS"` |
| Select Poppler | `-Poppler "D:\Poppler\Library\bin"` |
| Skip optional components | `-NoNative` skips native builds. `-NoIfc` skips IFC dependencies. |

If the assistant cannot see the skills, check the scope, run `-Action check` and open a fresh session. Follow your organization's script policy. The old `cad/tools/install_skills.py` copies only two portable skills. Use `Install.cmd` for the complete suite.

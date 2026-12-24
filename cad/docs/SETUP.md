# 两技能便携安装 / Portable setup for two skills

[中文主页](../README.md) · [English home](../README_EN.md) · [实机验收 / Verification](VERIFICATION.md)

完整套件请双击仓库根目录的 `Install.cmd`。本页仅介绍两技能便携版，以下命令从 `cad` 目录执行。先解压软件包。建议在独立工程使用 Python 3.12 x64。使用已有环境时请核对版本。不要把试运行的模型、结果和本地资料库提交到仓库。

For all six skills, run `Install.cmd` at the repository root. Run the portable commands below from `cad`. Use a dedicated Python 3.12 x64 environment where possible. Keep test runs and private libraries out of version control.

| 模式 / Mode | 环境 / Environment | 入口 / Entry |
|---|---|---|
| 规划 / Plan | Python 3.10+ 标准库 / standard library | cad-plan-2d/scripts/project.py |
| 基础 / Basic | Python 3.10+, ezdxf, Pillow | cad-draw-2d/scripts/cad.py |
| 高级 / Advanced | Python 3.11–3.14, NumPy, Shapely, cadquery-ocp-novtk | cad-draw-2d/scripts/studio.py --base-only |
| 原生 / Native | Advanced + Windows x64, AutoCAD 2024 Core Console, .NET Framework compiler | cad-draw-2d/native/build.ps1 + studio.py |

需要读取 IFC 建筑模型时，用 `python tools/setup_env.py --ifc` 安装依赖，再用 `python tools/doctor.py ifc` 检查环境。见[操作和适用范围](../cad-draw-2d/references/repair.md)，[IFC 例子](../examples/ifc-cut.json)和 [STEP 例子](../examples/step-cut.json)。样例坐标只适合对应测试模型。

Use `python tools/setup_env.py --ifc` and `python tools/doctor.py ifc` to set up and check IFC support. See [commands and limits](../cad-draw-2d/references/repair.md). The example coordinates apply only to their test models.

## 1 · 环境 / Environment

~~~powershell
python tools/doctor.py plan
python tools/setup_env.py --advanced
$python = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $python tools/doctor.py advanced
~~~

只需基础功能可省去 --advanced。setup_env.py 会在 .venv 创建环境，默认通过 pip 下载依赖，仅复用本工具创建的环境。可用 --env 指向新目录。macOS/Linux 用 .venv/bin/python 代替 Windows 解释器。高级依赖需要适配平台的二进制包。已实际验证的组合见验收记录。

Omit --advanced for basic use. The installer creates .venv, downloads wheels through pip and checks installed packages. It will only reuse its own environment. Choose a new directory with --env. On macOS/Linux run .venv/bin/python directly. Advanced packages require compatible wheels. See verification for the environments actually exercised.

在同一操作系统、处理器和 Python 版本的联网环境准备 wheel，转移到离线电脑后执行第二条命令。Prepare wheels on a connected machine with matching OS, architecture and Python. Transfer the directory and run the second command offline.

~~~text
python -m pip download --only-binary=:all: -r requirements-advanced.txt -d wheels
python tools/setup_env.py --advanced --wheels wheels
~~~

## 2 · 安装技能 / Skill installation

| 宿主 / Host | 当前项目 / Project | 个人 / Personal |
|---|---|---|
| [Codex](https://developers.openai.com/codex/skills/) | .agents/skills | ~/.agents/skills |
| [Claude Code](https://code.claude.com/docs/en/skills) | .claude/skills | ~/.claude/skills |

~~~text
python tools/install_skills.py codex --project .
python tools/install_skills.py claude --project .
python tools/install_skills.py codex --user --skill plan
python tools/install_skills.py claude --user --skill draw
~~~

以上为互相独立的选择。用 --project 指向已有工程目录，或用 --user 安装给当前用户。只选一个作用域，避免重名。也可以手动复制完整的技能目录。遇到已有同名目录会停止，请先备份并对比。新会话中用 $cad-plan-2d 或 /cad-draw-2d 调用，具体取决于宿主。安装器不复制虚拟环境、DLL 或工作样例。用绝对路径告诉助手使用哪个 Python。安装目录的原生插件需在该拷贝下编译，或显式提供自己编译的 DLL。

Each line is an independent choice. Use an existing directory with --project or use --user. Choose one scope per host. You can also copy a complete skill folder manually. Existing skills are preserved. Back up and compare before replacing them. Start a new session and invoke the skill by name, such as $cad-plan-2d in Codex or /cad-draw-2d in Claude Code. The installer excludes virtual environments, compiled DLLs and working examples. Supply the absolute Python path to your assistant. Compile inside the installed drawing skill or pass your own compiled bridge via --dll.

## 3 · 生成自制试件 / Build original fixtures

~~~powershell
& $python examples/generate.py artifacts/fixtures
& $python cad-draw-2d/scripts/studio.py artifacts/fixtures/offset.step --kind offset --spec artifacts/fixtures/offset.json --out artifacts/base --base-only
~~~

BASE_ONLY 仅生成几何、尺寸和计划。原生框和表要到下一步写入。删除试件副本中 JSON 的 route 字段可让程序自行选线。不要覆写已确认的路径。输入和输出均使用新的空位置。

BASE_ONLY produces the drawing base and intent. Native frames and tables are added in the next step. Remove route from a copy of a fixture spec to exercise automatic selection. Preserve any approved path. Use new output paths on every run.

## 4 · 原生 DWG / Native DWG

在 Windows PowerShell 中执行。使用本机已授权的 AutoCAD 2024。默认安装路径之外，可指定 AUTOCAD_CORE，并给 build.ps1 传入 -CadDir。编译器、Core Console、字体和绘图设备需要本地可用。工具使用隔离配置且不会附着已打开的绘图窗口。中文和空格目录已在本机测试。临时目录请使用不带分号的本地盘目录。

Run in PowerShell with a licensed local AutoCAD 2024 installation. For a custom install, set AUTOCAD_CORE and pass the corresponding -CadDir to build.ps1. The framework compiler, Core Console, fonts and plotting device must be available. The native bridge runs in an isolated profile. Chinese paths and spaces were tested. Use a local TEMP directory without semicolons.

~~~powershell
& ./cad-draw-2d/native/build.ps1
& $python tools/doctor.py native
foreach ($kind in 'offset','aligned','assembly') {
    & $python cad-draw-2d/scripts/studio.py "artifacts/fixtures/$kind.step" --kind $kind --spec "artifacts/fixtures/$kind.json" --out "artifacts/$kind"
    if ($LASTEXITCODE -ne 2) { throw "Review the log for $kind" }
}
~~~

逐页查看 review.json 和 native/sheet.pdf、sheet.dwg。--base-only 与 REVIEW 都返回 2，必须看状态。Review the per-page review.json and native/sheet.pdf and sheet.dwg. Always inspect status when code 2 is returned.

| 命令 / Command | 0 | 1 | 2 | 3 |
|---|---|---|---|---|
| project.py | 预检完成 / preflight | 阻断 / blocked | 待核 / review | — |
| cad.py | 同源回读一致 / round-trip OK | 失败 / error | 待核 / review | 有差异 / difference |
| studio.py | — | HOLD 或失败 / hold or error | REVIEW 或 BASE_ONLY | — |

[中文高级字段](../cad-draw-2d/references/advanced.md) · [English drawing reference](../cad-draw-2d/references/manual.en.md) · [安全说明 / Security](../SECURITY.md)

# 安装 CAD Skills 1.8.3

[English](INSTALL_EN.md) · [项目首页](../README.md) · [安装实测](../reports/1.8.3.md)

## Windows 双击安装

1. 下载 [GitHub 最新 ZIP](https://github.com/MEspeace/CAD-Skills/archive/refs/heads/main.zip)。选择“全部解压”，放到例如 `D:\CAD-Skills` 的普通本地目录。
2. 打开含有 `Install.cmd` 的目录，双击运行。首次安装需要联网获取依赖。安装完成会显示 `Ready`，每个目标客户端应显示 `6/6`。
3. 如果发现同名技能，按 `Y` 把旧目录备份到本次安装记录再迁移，按 `N` 取消。新用户无需选择。
4. 重新打开 Codex 或 Claude Code，新建会话。试发“请用 cad-draw-2d 的内置孔板样例生成 DXF，回读中心孔直径并复审尺寸”。

客户端需要用户自行安装和登录。未找到命令行时，安装器仍会注册技能，桌面客户端可以在新会话中发现它们。安装过程不启动 AutoCAD 或 SolidWorks，不需要提供 AI 密钥。

<a id="clients"></a>
## 只装一个客户端或一个项目

以下命令在解压目录的 PowerShell 中运行。每行是一种独立选择。

```powershell
.\Install.cmd -Client codex
.\Install.cmd -Client claude
.\Install.cmd -Client both
.\Install.cmd -Client both -Project "D:\Work\Pump"
```

默认根目录为用户主目录。`-Project` 指向已存在的项目目录。安装器将完整套件保存在同一根目录下的 `.cad-skills` 中。两个助手的入口分别位于 [Codex 的 `.agents/skills`](https://learn.chatgpt.com/docs/build-skills) 和 [Claude Code 的 `.claude/skills`](https://code.claude.com/docs/en/skills)。项目级入口包含本机路径，已配置 Git 忽略规则。在安装项目内打开新会话即可使用。

| 安装内容 | 检测和处理方式 |
|---|---|
| Python | 查找 64 位 Python 3.11–3.14。找不到时，从 NuGet 取得经过 SHA-256 校验的独立 CPython 3.12.10 |
| Python 依赖 | 在专用虚拟环境安装 DXF、数值计算、STEP 几何库，检查导入与依赖。Python 3.12 默认尝试 IFC，缺包时保留机械与二维功能 |
| 工程 Token | 记录图元、尺寸与来源文件及版次的对应关系。随六个技能安装 `shared/engtokens` 和审图脚本，支持本地核验 AI 回执 |
| PDF | 检查 `pdfinfo`、`pdftotext`、`pdftoppm`。缺少时安装经摘要校验的 Windows Poppler |
| AutoCAD | 检查 Core Console、三份托管程序集和 .NET Framework 编译器。该桥支持检测到的 24.x 接口系列，实测 AutoCAD 2024。新版 .NET 接口另需适配 |
| SolidWorks | 检查应用和两份 Interop 库，编译建模、特征树、原生读取、参数、齿轮和装配相关程序。实测 SolidWorks 2025 |
| 验收 | 生成一张新 DXF，检查四条尺寸、回读结果、工程 Token 记录与 AI 复审任务。验证完成后注册六个入口 |

商业软件、许可证、商业字体和企业模板由使用方提供。安装器跳过缺失的原生应用，保留能运行的功能。原生接口编译失败时保留原版本，见下方排查命令。AutoCAD 2025 起的运行时差异见 [Autodesk 兼容性表](https://help.autodesk.com/cloudhelp/2025/ENU/AutoCAD-Customization/files/GUID-A6C680F2-DE2E-418A-A182-E4884073338A.htm)。

## 验证并画第一张图

```powershell
.\Install.cmd -Action check
$run = "$HOME\.agents\skills\cad-draw-2d\run.cmd"
& $run status
& $run sample "$HOME\cad-first-plate"
& $run preview "$HOME\cad-first-plate\drawing.dxf" "$HOME\cad-first-plate\preview.svg"
```

仅安装 Claude Code 时将 `.agents` 改为 `.claude`，并在检查命令中加 `-Client claude`。项目安装把 `$HOME` 换成对应项目的完整路径，并保持 `-Project` 参数一致。每次出图使用新的输出目录。

样例对应 140 × 88 mm 孔板，中心孔 ⌀34 mm。`audit.json` 中的 `ROUNDTRIP_OK` 表示文件回读通过。`review181/visual.json` 交给 AI 检查。单独执行脚本时，`PENDING` 表示等待 AI 回执。缺模型、任务书或 PDF 的核对项可返回 `HOLD`。可在 [审图指南](../cad/cad-draw-2d/references/review181.md) 查看状态、人工清单和外部授权说明。

```powershell
& $run review --help
& $run review reopen --dwg "D:\Work\part.dwg" --out "D:\Work\check-01"
& $run tree -Source "D:\Work\plate.step" -Name Plate -Profile CN-M -Projection first -OutDir "D:\Work\tree-01"
```

最后两条使用本机对应的原生程序。替换为自己的输入路径。运行 SolidWorks 重建前保存工作并关好现有会话。图纸和模型保存在用户指定的任务目录，更新时独立保留。

## 更新和回滚

下载新版并重新运行 `Install.cmd`。内容和环境相同时复用当前版本。更新先构建并验证新版本，再替换入口。程序中断后，下次启动会检查未完成的安装记录。

```powershell
.\Install.cmd -Client both -Migrate
.\Install.cmd -Action rollback
```

`-Migrate` 在明确同意后备份并替换所有目标同名入口，包含旧式用户级 `.codex/skills` 中的同名技能。`rollback` 恢复这个安装根目录最近一次有改动的整笔安装。首次安装回滚会撤销注册，已有的旧技能恢复原位。运行环境和历史文件继续保留在 `.cad-skills`，避免影响尚在使用的会话。入口被手动改过时回滚会先停止并提示路径。

<a id="offline"></a>
## 准备离线电脑

在可联网的 Windows x64 电脑上运行以下命令，选择新的输出目录。

```powershell
.\Install.cmd -Action prepare -Wheelhouse "D:\CAD-Offline"
```

将完整解压目录和 `CAD-Offline` 文件夹一起复制到离线电脑。在解压目录运行以下命令，使用与离线包匹配的 Python 3.12。

```powershell
.\Install.cmd -Offline -PortablePython -Wheelhouse "D:\CAD-Offline"
```

也可以将依赖文件夹命名为 `offline`，放在 `Install.cmd` 旁边，直接双击安装。安装器识别 `offline/packages.json` 后会使用这套本地依赖。

离线包包含 Python、Poppler、Python wheel 和摘要清单，不包含商业软件。下载来源为 [Python NuGet](https://www.nuget.org/packages/python/3.12.10)、[Poppler Windows](https://github.com/oschwartz10612/poppler-windows/releases/tag/v26.09.0-0) 和配置的 Python 包源。校验失败时重新复制依赖包。

## 自定义路径和排查

| 需要处理的情况 | 选择的参数 |
|---|---|
| 有多套 Python | `-Python "D:\Python312\python.exe"` |
| 使用独立 Python | `-PortablePython` |
| 多套 AutoCAD | `-AutoCAD "C:\Program Files\Autodesk\AutoCAD 2024"` |
| 自定义 SolidWorks 位置 | `-SolidWorks "D:\Program Files\SOLIDWORKS Corp\SOLIDWORKS"` |
| 自备 Poppler | `-Poppler "D:\Poppler\Library\bin"` |
| 只使用 DXF、STEP 和审图引擎 | `-NoNative` 跳过原生编译，`-NoIfc` 跳过建筑 IFC 依赖 |

若安装后助手仍未显示技能，先核对安装范围、`-Action check` 和新会话工作目录。企业策略限制脚本执行时按本机管理要求运行。旧的 `cad/tools/install_skills.py` 只安装规划和绘图两个便携技能，完整安装使用仓库根目录的 `Install.cmd`。

# SOLIDWORKS 原生机械样件

程序使用 Windows x64 上的 SOLIDWORKS 2025、.NET Framework 4.x、已授权软件随附的 Interop 库和中文模板 gb_part.prtdot、gb_a3.drwdot。模板目录为 ProgramData 下的 SOLIDWORKS / SOLIDWORKS 2025 / templates。脚本默认从 D 盘安装目录读取 DLL，可用 -Install 传入实际安装目录。先检查软件、模板和运行权限。把整个 five 子目录复制到当前工作区再编译。只在独立空实例工作，不关闭已有文档。不要在运行期间向自动化实例添加其他文件。

在工作副本中运行 PowerShell。输出目录名只能用英文、数字、下划线及连字符，生成时使用全新名称。零件种类和版本均允许多选，省略某类筛选则生成该类的全部组合。

```powershell
.\build.ps1
Set-Location -LiteralPath run
.\Native.exe Review01 CN-M Bearing
.\Native.exe Review01 --check CN-M Bearing
.\Native.exe Review01 --links CN-M Bearing
.\Native.exe All35
```

- 文件名为类别和版本代码。Shaft、Flange、Gear、Bearing、Case 对应轴、法兰、齿轮、轴承座、箱体。可选版本为 CN-M、ISO-M、EN-M、DE-M、UK-M、US-M、JP-M。
- 生成时按型号调用 Families、Ops、Gear 和 Seat 创建原生特征，Sheets 与 Layout 负责原生工程图和排版，Plan、Geo 与 Pilot 做几何及文件验收。临时记录并恢复尺寸输入和自动三视图缩放首选项。生成后自动重开原件和编辑副本，编辑副本位于 edits。同名文件勿混放。--check 同时验证原件和程序生成的编辑文件对。--links 独立打开每张原始图纸检查搬移后的引用。
- 输出 PDF 仅为设计审阅。多份编辑副本和原件可能拥有相同文件名，须在干净实例按组打开。若遇到打开或保存警告、丢失引用、尺寸不符、几何异常，须记录问题并修复，不得把失败样本计作交付。
- 读 Guide.md 和 editions.json 了解设计假设与修改限制。用户手动更改零件无需编译。源码为这五个示例族的生成与回归工具，内置固定测试值。扩展规格需要同步调整初始几何、排版、驱动尺寸、公式和预期值，不得直接套用验收结果。

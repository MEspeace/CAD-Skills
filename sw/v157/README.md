# SOLIDWORKS 1.5.7 本机开发记录

[使用边界与校核策略](../solidworks-automation/references/mechanical/reconstruction157.md) · 实测报告 · 交互图册

## 使用

Windows x64、SolidWorks 2025、.NET Framework 64 位编译器及本机 Interop、PowerShell、Python 3.12、Poppler 的 pdftoppm 和 [CAD Python 依赖](../../cad/requirements-advanced.txt)。依赖当前仓库中的 native、sw/v154、sw/v156、CAD 与五类生成器源文件。首次运行前审查脚本。只处理授权的本机文件，已有 SolidWorks 会话时停止。

从 MechanicalStudio 目录执行。输入目录中放入名称为标识符加 .step 的文件。文件名以英文字母开头、最长 20 位，支持数字、短横线与下划线。配置支持 CN-M、ISO-M、EN-M、DE-M、UK-M、US-M、JP-M。该批次 UK-M、JP-M 与 US-M 使用第三角，其他用第一角。接单应先确认项目投影，设计假设由实际项目另核。

```powershell
$src = './runs/1.5.7/sw/candidates'
./sw/v157/Run157.ps1 -Mode plan -InputRoot $src -Cases 'Robot6=CN-M'
./sw/v157/Run157.ps1 -Mode online -InputRoot $src -Cases 'Robot6=CN-M'
./sw/v157/Run157.ps1 -Mode verify -InputRoot $src -Result ../outputs/SW-157-local
```

- plan 仅做原始单件审查。超出范围时报错。test 对新目录运行原生建模、自动改参、真实回调、搬移重开、隐藏厚度的故障副本和独立校核。使用 -Result 指定未使用的输出目录。原始测试的输入组合如下。
- online 启动自动 A→B→A′ 在线核对试验。每次通过后将工作树 trial 下对应零件的 latest.json 原子更新。只支持零件厚度和首组圆孔直径的受控上调以及回退，必须保留初始数据。每次核对失败保留工作证据。本轮正式八件主测试使用 test 事件模式并另做离线复核，其中齿扇再用 online 做单件同步验收。
- watch 仅用于明确请求的交互。它创建独立文档副本和可见窗口。按需更改 Thickness@Blank 或 BoreDia1@Bores1Sketch，强制重建并保存工作副本。厚度只支持原值的 0.7 至 1.4 倍，首组直径只支持原值至增大 0.10 mm。避免操作当前工程图、重命名或另存为。需确认几何无干涉。Ctrl+C 停止监听并保留用户工作会话。可见模式尚未做长期手工稳定性测试，未安装后台服务。
- verify 使用原始 STEP 对最终交付图模重验，必须保留源数据。演示输入未包含在 Git 或压缩包内，来源链接及 SHA-256 见输出目录 sources.json。8 个试件是 19 个可识别候选中挑选的功能测试集。

```powershell
$cases = @('Robot6=CN-M','OAM189=ISO-M','FC1830=EN-M','Core177=DE-M','U320=UK-M','Robot9=US-M','Core182=JP-M','OAM87=CN-M')
./sw/v157/Run157.ps1 -Mode test -InputRoot $src -Cases $cases -Result ../outputs/SW-157-recheck
```

## 复验依据

实际图纸三向正投影及全剖依据原 STEP 归一化实体，改参版按原端面实拉伸和扩大圆孔独立计算。纸面 0.01 mm 是数值验收阈值，不能代替制造公差。STEP 双向差上限取 0.0005 mm³ 与参照体积的千万分之一中的较大者。另核对原生引用、比例、剖切面、标注数值与图层打印资料。装配配合、任意多配置、自由曲面和原始设计意图超出本版范围。

## Scope

Single-body prismatic recovery, native sketches, grouped through holes, save notifications and rollback. Complex perimeter sketches may remain underdefined. Rebuilt feature history is inferred. Event snapshots stay in review status. No deployment, manufacturing release, or unattended certification.

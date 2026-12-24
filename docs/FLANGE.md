# 用 GB 机械制图规则画一张 A3 连接法兰

[首页](../README.md) · [English](FLANGE_EN.md) · [安装](INSTALL.md) · [CN-M 离线规则卡](../cad/cad-plan-2d/references/profiles/CN-M.md)

## 你会得到什么

一个带可编辑特征树的 SolidWorks 零件、STEP 文件和一张 A3 横式连接法兰图。最终零件图交付 DWG 和 PDF。关联的 SolidWorks 工程图和投影检查页另存，供核对模型。

FL001 是教学用机械连接法兰。外径、孔位和厚度取自任务书。示例采用中国机械制图规则，未指定管法兰系列、压力等级或密封面。

## 需要什么软件

在 Windows x64 上安装并登录 Codex 或 Claude Code，按[安装指南](INSTALL.md)安装 CAD Skills。请自备 SolidWorks 和 AutoCAD。示例使用仿宋和 ISOCPEUR 字体，安装器可准备 Python 和用于检查 PDF 的 Poppler。

![FL001 从 AutoCAD 实际打印的 A3 评审图](flange-a3.png)

## 1　新会话里直接这样说

在安装了六个技能的 Codex 或 Claude Code 中粘贴下面的任务。无需逐一输入技能名。

> 请先在 SolidWorks 建立可编辑的连接法兰，再用 AutoCAD 出一张中文 A3 零件图。图号 FL001，版次 A。按中国机械制图配置 CN-M，第一角法，毫米，横式，左侧装订，比例 1:1。盘体外径 140、厚 16。单侧同轴凸台直径 76、净高 12。中心通孔直径 40。直径 110 的分度圆上有 6 个直径 12 的均布通孔。从凸台端看第一个孔在正上方。保留完全约束草图、驱动尺寸和圆周阵列。
>
> 以过轴线和上下两孔的全剖为主视图，右侧放对正的端视图。右下角留中文标题栏，设计署名写生成模型名，校核、批准和日期留空。材料、公差和表面要求待定。保存重开后检查孔口后方可见边、孔数、尺寸、剖面线和 PDF 字形。交付 SLDPRT、STEP、单张 DWG 和 PDF，校核页另存。

## 2　确认参数与出图规则

[八个输入量](../examples/flange-cn.txt)分三组。外径和厚度确定盘体，凸台径、凸高及中心孔定义轴向轮廓，分度圆直径、孔数和孔径确定安装孔组。先核 16 + 12 = 28 mm，阵列半径 110 ÷ 2 = 55 mm，等分角 360° ÷ 6 = 60°。孔边到外圆的最小径向距离为 9 mm，孔边到凸台为 11 mm。这些是几何余量，强度和配合仍需项目依据。

| 项目 | 本例采用的设置 |
|---|---|
| 幅面与图框 | A3 横式 420 × 297 mm，左 25 mm，其余三边各 5 mm |
| 表达 | 第一角法，轴向全剖和端视图同高。中心孔不画剖面线 |
| 图线与字体 | 粗细 0.50 / 0.25 mm，中心线与分度圆用细点画线，中文仿宋，字母和数字 ISOCPEUR |
| 标题栏 | 连接法兰、FL001、版次 A、1:1、A3、mm、第 1 张共 1 张。示例为评审栏 |
| 依据 | 在本地卡中定位图幅、图线、尺寸和剖切条目。有批准的企业图签时先套用项目模板 |

## 3　看模型，再看图

1. 在 SolidWorks 打开 `FL001_A.SLDPRT`。依次展开 `Base`、`Hub`、`BoreCut`、`BoltCut` 和 `BoltCircle`。这次重开读到四个完全约束的草图、一个圆周阵列和两条方程。改板厚时总高应跟随变化。
2. 左图 A-A 表示材料与孔腔。读出外径、凸台径、中心孔径、板厚及凸高。剖到的两只安装孔和中心孔均须保留可见后缘，四块材料用同向剖面线。
3. 右图表示孔组。沿分度圆数六个孔，检查 `⌀110` 和 `6×⌀12`，对应第一个孔在正上方。轴向尺寸链已给出 16 和 12，总高 28 用于核对，避免再把它作为独立控制尺寸。
4. 打开最终 PDF，选择 A3、实际大小、100% 打印。检查直径符号、斜向文字和尺寸线连接处，尤其留意 PDF 文字提取时把一条标注拆成几个片段。

## 4　按命令复现

使用含本教程的源码与同一提交的安装器。需要 Windows、兼容的 SolidWorks 和 AutoCAD、Poppler、仿宋和 ISOCPEUR 字体。先保存并关闭自己的 SolidWorks 会话。在仓库根目录运行 PowerShell，Claude Code 用户把 `.agents` 换成 `.claude`，最后一行的署名换成 `Claude`。首轮可只运行 plan 检查参数。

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

`build` 的 `REVIEW` 状态对应退出码 2。若看到 `HOLD`，先查原因。固定示例排版器只接受这个版本的 FL001，不对任意改尺寸的法兰套用同一排版。

| 位置 | 用途 |
|---|---|
| `run/models/FL001_A/` | 原生零件、关联 SLDDRW、STEP 和重开结果。SLDDRW 供检查模型关联 |
| `run/drawings/FL001_A/` | 多页投影、孔位和模型核对资料，单独存档 |
| `A3/native/sheet.dwg`、`sheet.pdf` | 最终单张中文 A3 零件图 |
| `A3/checks.json`、`A3/review/` | 专项剖面核对、工程 Token、打印图块和逐尺寸复核任务 |

## 5　读懂实测结果

本例模型与独立参照实体的差集体积均为 0。DWG 重开后，轴向剖视可见线总长 456 mm，截面与端视图在 0.006 mm 比对容差内未发现缺线或多线。程序另核六段后缘、四个剖面区和七条原生尺寸。首次测试发现剖切字母与尺寸挤在一起，随后还发现直径符号重复和倾斜文字被拆读。修正后重新出图，六个打印分区和七条尺寸均完成 AI 复审。

命令行生成的复审任务由当前助手逐项查看并回填，详见[复审流程](../cad/cad-draw-2d/references/review181.md)。没有回执时保留 `PENDING`。本例保留评审状态，供学习和验证。生产用途还需要材料、公差、表面要求和项目批准。

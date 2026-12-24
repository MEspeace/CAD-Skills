# CAD Skills 1.8.3 · AutoCAD 与二维制图

[English](README_EN.md) · [审图流程](cad-draw-2d/references/review181.md) · [投影与修复](cad-draw-2d/references/review182.md) · [便携版配置](docs/SETUP.md)

在仓库根目录双击 `Install.cmd` 安装后，告诉助手要画什么、已有哪份图或模型、最后需要什么文件。CAD 技能负责选视、排版、绘图和回读。需要原生 DWG 时，请准备兼容的 AutoCAD。

![自制法兰壳体的阶梯剖、原生尺寸与公差框，AutoCAD 实际打印页](docs/images/offset.png)

*左侧是尺寸、公差框和剖切路径，右侧是阶梯剖。公差只用于测试标注。*

## 选用哪个技能

| 目录 | 适用任务 | 需要的环境 |
|---|---|---|
| [cad-plan-2d](cad-plan-2d/SKILL.md) | 整理图纸要求、标准、单位、视图关系、版次与待确认项 | 可直接阅读，程序预检仅用 Python 标准库 |
| [cad-designer](cad-designer/SKILL.md) | 选择视图、剖面、局部表达和尺寸链 | 任务要求、模型或原图 |
| [cad-automation](cad-automation/SKILL.md) | 操作 AutoCAD、回读 DWG 并核对实际打印页 | AutoCAD 与本机编译接口 |
| [cad-draw-2d](cad-draw-2d/SKILL.md) | 从任务 JSON 生成 DXF，回读尺寸和图层，导出 SVG 预览 | 基础 Python 环境 |
| [绘图技能的高级路径](cad-draw-2d/references/advanced.md) | 从 STEP 推导候选剖面，写原生公差框和分层明细表，重开 DWG 核对并打印 | 高级 Python 环境。原生输出另需 Windows 和 AutoCAD 2024 |

中国、ISO、欧洲 EN、德国、英国、美国、日本各有机械与建筑卡，见 [14 套中英文规则卡](cad-plan-2d/references/index.md)。[中英文样图及核验方法](docs/REGIONS.md)可按配置查阅。配置用于选版和检查输入。原生公差框与装配明细的实测范围为 **CN-M、毫米、A3 横向**。EN-A、DE-A、UK-A 仍需复核项目适用版次。

## 第一张图

新建会话，告诉助手“使用 cad-draw-2d 画内置孔板，回读中心孔直径并列出待核项”。也可以用下面的命令直接生成图纸。外形应为 140 × 88 mm，中心孔应为 ⌀34 mm。

```powershell
$run = "$HOME\.agents\skills\cad-draw-2d\run.cmd"
& $run sample "$HOME\plate-01"
& $run preview "$HOME\plate-01\drawing.dxf" "$HOME\plate-01\preview.svg"
```

Claude Code 用户把 `.agents` 改成 `.claude`。样例生成 DXF 和复审清单。需要验证打印线型时，用 AutoCAD 原生流程重新打开 DWG 并对照打印页。

## 图纸检查示例

- **孔口有没有漏线？** 对照 STEP 剖切后的实体，看孔内是否误填剖面线，孔口后方的可见边是否画全。没有模型时，可提供独立的[轮廓参照](cad-draw-2d/references/outline.md)。缺少依据的项目标为 `HOLD`，等待补证。
- **标注和实际尺寸一致吗？** 重开文件，逐条比较测量值、显示文字和比例。重点找出只改了数字、几何没变的尺寸，以及互换了文字的标注。
- **同名零件有没有混用？** 按原始装配清单核对 `CONFIG` 配置列。跨页时检查列顺序、零件名称和数量。
- **打印后还能分清虚实线吗？** 对照 DWG 和打印页，查看隐线间隔、引线交叉和文字遮挡。

![装配台架与含配置列的装配明细表](docs/images/assembly.png)

同名支座分别使用 Default 和 Rev-B。查看[明细续页](docs/images/continuation.png)、[旋转剖](docs/images/aligned.png)及[改错验证记录](docs/VERIFICATION.md)。图片取自本项目自建 STEP 的 AutoCAD 打印输出，可用 [生成程序](examples/generate.py) 重建。

### 技术说明

- [图纸、图框与标题栏设置](cad-draw-2d/references/startup171.md)
- [模型、任务书和图纸核对](cad-draw-2d/references/triangle170.md)
- [陌生图纸匹配](cad-draw-2d/references/unlinked.md)
- [MCP 工具按需加载](cad-draw-2d/references/mcp180.md)

公差、功能基准、加工尺寸和装配序号取自任务资料。陌生 DWG 先匹配模型，再列出差异和未覆盖项。

<details>
<summary>更多专题</summary>

#### 视图与剖切

- [设置幅面和图签](cad-draw-2d/references/startup171.json)
- [编制图纸目录](cad-draw-2d/references/project171.json)
- [对照模型检查投影](cad-draw-2d/references/projection170.md)
- [选择视图和原生尺寸](cad-draw-2d/references/expression161.md)
- [选择斜向视图](cad-draw-2d/references/inclined163.md)
- [表达斜槽与凸台的真形](cad-draw-2d/references/shape163.md)
- [检查阶梯剖与截面](cad-draw-2d/references/offset157.md)
- [运行多段剖视检查](cad-draw-2d/references/run157.md)
- [检查单件全剖与后方可见边](cad-draw-2d/references/review156.md)
- [从单个实体出图](cad-draw-2d/references/run156.md)
- [安排局部剖视、放大图和引线](cad-draw-2d/references/local158.md)
- [在同一页排布多个放大图](cad-draw-2d/references/multi159.md)
- [长轴中间打断省略画法](cad-draw-2d/references/shaft159.md)
- [检查自动出图有没有漏线](cad-draw-2d/references/drafting.md)

#### 尺寸

- [按文字尺寸建立板件](cad-draw-2d/references/brief161.md)
- [对照任务书检查尺寸](cad-draw-2d/references/intent170.md)
- [选择尺寸链](cad-draw-2d/references/chain161.md)
- [标注不同方向的孔位](cad-draw-2d/references/bore162.md)
- [排查跨视图和跨页重复标注](cad-draw-2d/references/ownership162.md)
- [找出尚未覆盖的面](cad-draw-2d/references/coverage163.md)
- [核对孔段和加工坐标](cad-draw-2d/references/production160.md)
- [逐面核对尺寸依据](cad-draw-2d/references/size160.md)
- [核实加工尺寸来源](cad-draw-2d/references/size159.md)
- [核对多向尺寸与曲面](cad-draw-2d/references/size157.md)
- [核对技术要求](cad-draw-2d/references/requirements161.md)
- [按工艺资料核对工序与装夹](cad-draw-2d/references/process162.md)

#### 装配

- [检查孔轴位置与零件重叠](cad-draw-2d/references/measured153.md)
- [选择装配剖视](cad-draw-2d/references/detailed152.md)
- [核对装配图细节](cad-draw-2d/references/production.md)

#### 修复旧图

- [仅剩一张残图时核对依据](cad-draw-2d/references/single.md)
- [找回缺失的局部图或剖面](cad-draw-2d/references/intent.md)
- [用原始模型匹配视图](cad-draw-2d/references/raw.md)
- [检查相切轮廓断线](cad-draw-2d/references/gap160.md)
- [用三维参照验证修复副本](cad-draw-2d/references/repair.md)

#### 建筑

- [区分相似楼层与切高](cad-draw-2d/references/partial.md)
- [检查防水、锚固和多专业节点](cad-draw-2d/references/coord154.md)

</details>

[开源许可](LICENSE) · [来源与标准说明](ATTRIBUTION.md) · [安全与隐私](SECURITY.md) · [参与开发](CONTRIBUTING.md)

仓库包含离线索引与项目规则，不附标准原文、第三方 CAD 安装程序、商业教学图纸或编译后的插件。

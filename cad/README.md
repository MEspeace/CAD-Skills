# CAD Skills 1.8.3 · AutoCAD 与二维制图

[English](README_EN.md) · [审图流程](cad-draw-2d/references/review181.md) · [投影与修复](cad-draw-2d/references/review182.md) · [便携版配置](docs/SETUP.md)

解压完整项目后双击上级目录的 `Install.cmd`。本目录有四个 CAD 技能，分别负责地区规则、视图方案、二维出图和 AutoCAD 原生操作。它们与两项 SolidWorks 技能共用工程 Token 引擎。

![自制法兰壳体的阶梯剖、原生尺寸与公差框，AutoCAD 实际打印页](docs/images/offset.png)

*自制法兰壳体，外廓 150.25 × 90 mm。左侧标出尺寸、公差与剖切路径，右侧是阶梯剖视图。图中的公差为软件试验值。*

## 选用哪个技能

| 目录 | 适用任务 | 需要的环境 |
|---|---|---|
| [cad-plan-2d](cad-plan-2d/SKILL.md) | 整理图纸要求、标准、单位、视图关系、版次与待确认项 | 可直接阅读，程序预检仅用 Python 标准库 |
| [cad-designer](cad-designer/SKILL.md) | 选择视图、剖面、局部表达和尺寸链 | 任务要求、模型或原图 |
| [cad-automation](cad-automation/SKILL.md) | 操作 AutoCAD、回读 DWG 并核对实际打印页 | AutoCAD 与本机编译接口 |
| [cad-draw-2d](cad-draw-2d/SKILL.md) | 从任务 JSON 生成 DXF，回读尺寸和图层，导出 SVG 预览 | 基础 Python 环境 |
| [绘图技能的高级路径](cad-draw-2d/references/advanced.md) | 从 STEP 推导候选剖面，写原生公差框和分层明细表，重开 DWG 核对并打印 | 高级 Python 环境。原生输出另需 Windows 和 AutoCAD 2024 |

中国、ISO、欧洲 EN、德国、英国、美国、日本各有机械与建筑卡，共 [14 套完整双语规则卡](cad-plan-2d/references/index.md)。[28 张中英文样图的核验结果与复跑方法](docs/REGIONS.md)可按配置查阅。配置用于选版和检查输入。原生公差框与装配明细的实测范围为 **CN-M、毫米、A3 横向**。EN-A、DE-A、UK-A 仍需复核项目适用版次。

## 第一张图

新建会话，告诉助手“使用 cad-draw-2d 画内置孔板，回读中心孔直径并列出待核项”。也可以用下面的命令直接生成图纸。中心孔应为 34 mm。

```powershell
$run = "$HOME\.agents\skills\cad-draw-2d\run.cmd"
& $run sample "$HOME\plate-01"
& $run preview "$HOME\plate-01\drawing.dxf" "$HOME\plate-01\preview.svg"
```

Claude Code 用户把 `.agents` 改成 `.claude`。样例生成 DXF 和复审清单。需要验证打印线型时，用 AutoCAD 原生流程重新打开 DWG 并对照打印页。

## 图纸检查示例

- [轮廓完整性检查](cad-draw-2d/references/outline.md)区分文件一致和独立几何证据。STEP 剖视在导出前、重开后核对可见边。基础任务可提供独立轮廓，缺证时明确标为未验证。

- 按图元标识和回读句柄逐条核对尺寸。实测值、显示文字、几何块及倍率分别检查，能发现单纯改字或互换两条文字。
- 分层表保留独立 CONFIG 列，按原始输入逐格复核，同一张表跨页保留列结构。
- 自动处理含中文和空格的本地临时目录。增加安装、依赖检测和可复现样例。

![装配台架与含配置列的装配明细表](docs/images/assembly.png)

同名支座分别使用 Default 和 Rev-B。查看[明细续页](docs/images/continuation.png)、[旋转剖](docs/images/aligned.png)及[六组改错验证](docs/VERIFICATION.md)。图片取自本项目自建 STEP 的 AutoCAD 打印输出，可用 [生成程序](examples/generate.py) 重建。

### 技术说明

- [图纸、图框与标题栏设置](cad-draw-2d/references/startup171.md)
- [模型、任务书和图纸核对](cad-draw-2d/references/triangle170.md)
- [陌生图纸匹配](cad-draw-2d/references/unlinked.md)
- [MCP 工具按需加载](cad-draw-2d/references/mcp180.md)

公差、功能基准、加工尺寸和装配序号取自任务资料。陌生 DWG 先匹配模型，再列出差异和未覆盖项。

<details>
<summary>更多专题</summary>

- [预设 / Preset](cad-draw-2d/references/startup171.json)
- [图纸目录 / Sheet register](cad-draw-2d/references/project171.json)
- [原文校核 / Original brief](cad-draw-2d/references/intent170.md)
- [图模校核 / Projection audit](cad-draw-2d/references/projection170.md)
- [1.6.3 斜向选视 / Inclined views](cad-draw-2d/references/inclined163.md)
- [原面防漏 / Coverage](cad-draw-2d/references/coverage163.md)
- [斜槽与凸台 / Slots and bosses](cad-draw-2d/references/shape163.md)
- [1.6.2 多向孔位 / Hole locations](cad-draw-2d/references/bore162.md)
- [跨页标注 / Dimension ownership](cad-draw-2d/references/ownership162.md)
- [工序与装夹 / Operation drawings](cad-draw-2d/references/process162.md)
- [1.6.1 选图与原生尺寸 / View selection](cad-draw-2d/references/expression161.md)
- [尺寸链 / Dimension chains](cad-draw-2d/references/chain161.md)
- [文字出图 / Plate inputs](cad-draw-2d/references/brief161.md)
- [技术要求 / Technical notes](cad-draw-2d/references/requirements161.md)
- [1.6.0 孔段与加工尺寸 / Machining coordinates](cad-draw-2d/references/production160.md)
- [逐面补证 / Surface evidence](cad-draw-2d/references/size160.md)
- [共切轮廓 / Tangent outlines](cad-draw-2d/references/gap160.md)
- [1.5.9 多区域排版 / Multiple details](cad-draw-2d/references/multi159.md)
- [加工尺寸 / Machining evidence](cad-draw-2d/references/size159.md)
- [长轴断裂 / Broken shafts](cad-draw-2d/references/shaft159.md)
- [1.5.8 局部剖视、放大与标注 / Indexed detail views and annotation layout](cad-draw-2d/references/local158.md)
- [1.5.7 阶梯剖与独立验收 / Offset sections](cad-draw-2d/references/offset157.md)
- [程序入口 / Commands](cad-draw-2d/references/run157.md)
- [三向尺寸与曲面 / Feature evidence](cad-draw-2d/references/size157.md)
- [1.5.6 全剖与防漏线](cad-draw-2d/references/review156.md)
- [机械单件入口](cad-draw-2d/references/run156.md)
- [工艺决策、防水、锚固与多专业核对](cad-draw-2d/references/coord154.md)
- [孔轴、装配重叠和建筑节点](cad-draw-2d/references/measured153.md)
- [工艺、装配剖视与建筑表达](cad-draw-2d/references/detailed152.md)
- [加工、装配及建筑深化](cad-draw-2d/references/production.md)
- [自动出图与防漏线](cad-draw-2d/references/drafting.md)
- [单张残图的检查和恢复](cad-draw-2d/references/single.md)
- [多楼层与重损图恢复](cad-draw-2d/references/partial.md)
- [空白局部图与剖面恢复](cad-draw-2d/references/intent.md)
- [原始模型即时匹配](cad-draw-2d/references/raw.md)
- [三维参照和修复方法](cad-draw-2d/references/repair.md)

</details>

[开源许可](LICENSE) · [来源与标准说明](ATTRIBUTION.md) · [安全与隐私](SECURITY.md) · [参与开发](CONTRIBUTING.md)

基于 [Delancy 的 cad-skills](https://github.com/delancy827/cad-skills) 开发，保留 MIT 许可。仓库包含离线索引与项目规则，不附标准原文、第三方 CAD 安装程序、商业教学图纸或编译后的插件。

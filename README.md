# CAD Skills · 1.8.3 Preview

[English](README_EN.md) · [下载安装包](https://github.com/MEspeace/CAD-Skills/archive/refs/heads/main.zip) · [安装与更新](docs/INSTALL.md) · [实测记录](reports/1.8.3.md) · [文档索引](docs/README.md) · [全部报告](reports/README.md)

在 **Codex 或 Claude Code** 中描述零件、提供模型或交付一张旧图。CAD Skills 把需求整理成尺寸与约束，调用本机绘图工具，再将保存后的图纸和模型逐项核对。

## 第一次使用

1. 在 Windows x64 上[下载 ZIP](https://github.com/MEspeace/CAD-Skills/archive/refs/heads/main.zip)，完整解压到本地短路径。
2. 双击 **`Install.cmd`**。默认给两个客户端各装六个技能，共用一套 Python 环境和工程 Token 审图引擎。已有同名技能时，按 `Y` 备份并迁移，按 `N` 取消。
3. 重新打开助手，新建会话，试着发送下面这句话。

> 用 cad-draw-2d 运行内置孔板样例，输出到当前项目的新目录。打开 DXF，核对中心孔直径和外形尺寸，告诉我有哪些检查还缺依据。

样例的中心孔为 ⌀34 mm，外形 140 × 88 mm。它自带二维尺寸，能验证出图、文件回读和审图任务生成。缺少模型或打印依据的部分会显示 `HOLD`。

可以只装 [Codex 或 Claude Code](docs/INSTALL.md#clients)，也可以[准备离线环境](docs/INSTALL.md#offline)。本机有兼容的 AutoCAD、SolidWorks 时，安装器会自动编译对应接口。只有 Python 环境也可以生成 DXF、读取 STEP 和检查几何。

## 从零开始画一张国标 A3 零件图

[跟做连接法兰](docs/FLANGE.md) · [任务输入](examples/flange-cn.txt) · [单张出图脚本](examples/flange_a3.py)

从八个输入量建立可编辑的 SolidWorks 特征树，按第一角法排布轴向全剖和端视图。教程提供可复制的提问、命令和实际检查结果。

[![连接法兰 A3，左侧全剖，右侧端视图，右下为中文标题栏](docs/flange-a3.png)](docs/FLANGE.md)

## 从手头的资料开始

| 你有的资料 | 可以这样提要求 | 主要结果 |
|---|---|---|
| 尺寸或任务书 | “按国标画这块转接板，给我可改的三维零件和 A3 图。” | 需求清单、受支持结构的原生模型、投影视图 |
| 现有 STEP 或 SolidWorks 模型 | “选合适的剖切位置，放大密集孔区，检查有没有漏线。” | 视图与剖面、原生尺寸、纸面可读性检查 |
| 一张陌生 DWG | “找缺线、重线和尺寸覆盖，先列出修改依据。” | 定位结果、证据和修复预案 |
| 模型和图纸 | “核对孔位、曲线、隐藏边和标注，按风险列出差异。” | 图元和视图级差异、程序结果与 AI 复审记录 |

机械任务先确定三维结构再投影。仅有图纸时，系统依据已知尺寸、剖视和几何关系提出候选。原始图纸保留，修改落在授权副本上。

![实际打印的法兰壳体阶梯剖与尺寸](cad/docs/images/offset.png)

*自制法兰壳体的 AutoCAD 打印页。左侧标注外廓和剖切路径，右侧显示阶梯剖。图中公差用于软件试验。*

## 六个技能如何分工

| 技能 | 负责什么 |
|---|---|
| [cad-plan-2d](cad/cad-plan-2d/SKILL.md) | 选择地区规则、单位、图幅、线型和标题栏 |
| [cad-designer](cad/cad-designer/SKILL.md) | 安排基准、尺寸链、剖切和局部放大 |
| [cad-draw-2d](cad/cad-draw-2d/SKILL.md) | 从设计数据生成可编辑二维图，回读几何和尺寸 |
| [cad-automation](cad/cad-automation/SKILL.md) | 调用 AutoCAD 重开 DWG、打印并验证修复副本 |
| [sw-designer](sw/sw-designer/SKILL.md) | 规划特征树、尺寸驱动与装配自由度 |
| [solidworks-automation](sw/solidworks-automation/SKILL.md) | 建立原生零件、装配和工程图，重建后检查实际变化 |

[14 套中英文规则卡](cad/cad-plan-2d/references/index.md)覆盖中国、ISO、欧洲 EN、德国、英国、美国和日本的机械与建筑制图。可在任务中指定配置，例如 `CN-M` 或 `US-M`。跨单位核对时保留原值，内部使用毫米。

## 为什么还要查看打印图

下面是同一根凸轮轴。原图的隐藏圆弧由许多短段组成，每段都重新起笔，打印时连成实线。AI 从图块中发现问题后，生成端改用连续虚线，程序也增加了纸面空隙检查。

| 首次打印 | 重绘后 |
|---|---|
| ![隐藏圆弧印成实线](docs/cam-before.png) | ![修正后虚线间隔可见](docs/cam-after.png) |

**程序校核与 AI 复审默认开启，人工复核按需添加。** [工程 Token](shared/README.md)把视图、图元、尺寸和图块绑定到当前版次。助手逐项检查后提交回执。命令行单独运行时，`PENDING` 表示等待 AI 返回结果。需要人工清单时说“请再给我人工复核清单”。向外部模型发送资料前要获得授权。

## 实测与使用范围

[1.8.3 安装验证](reports/1.8.3.md)覆盖双客户端、离线依赖、原生编译和回滚。[上一轮绘图试验](reports/1.8.2.md)中，36 张 DWG 共注入 24 处改动，全部检出。12 张错图中 9 张修复通过，其余 3 张有 10 条隐线在主图上难以辨认，保留告警并另出放大图。SolidWorks 试件中 53 张草图达到完全约束，两个装配体恢复 20 个配合。

[二维绘图与建筑](cad/README.md) · [SolidWorks 使用说明](sw/README.md) · [审图命令](cad/cad-draw-2d/references/review181.md) · [版本记录](CHANGELOG.md)

<a id="contributors"></a>
## 项目贡献与来源

**[MEspeace](https://github.com/MEspeace)** 负责项目方向、工程需求和使用反馈。**Claude** 参与算法讨论、视觉复审、安装架构和文案核查。**Codex** 负责工具开发、自动化集成、实机测试和版本管理。

本项目基于 [Delancy 的 cad-skills](https://github.com/delancy827/cad-skills) 继续开发。[来源与许可](cad/ATTRIBUTION.md) · [CAD 许可](cad/LICENSE) · [SolidWorks 自动化许可](sw/solidworks-automation/LICENSE) · [设计技能许可](sw/sw-designer/LICENSE) · [参与开发](cad/CONTRIBUTING.md)

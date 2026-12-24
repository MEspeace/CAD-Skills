# CAD Skills · 1.8.3 Preview

[English](README_EN.md) · **[下载 Windows ZIP](https://github.com/MEspeace/CAD-Skills/archive/refs/heads/main.zip)** · [安装指南](docs/INSTALL.md)

把尺寸、STEP 模型或旧图交给 **Codex 或 Claude Code**，生成可编辑的 DXF、DWG 图纸或 SolidWorks 零件，再重开文件检查尺寸、漏线和打印效果。

<a id="从零开始画一张国标-a3-零件图"></a>
<p align="center">
  <a href="docs/FLANGE.md"><img src="docs/flange-a3.png" width="460" alt="连接法兰 A3 零件图，左侧为轴向全剖，右侧为端视图。点击查看教程"></a><br>
  <a href="docs/FLANGE.md">从尺寸到国标 A3 法兰图</a>
</p>

## 需要什么软件

| 实测环境 | 能做什么 |
|---|---|
| Windows x64 + Python | 画 DXF、读 STEP、检查几何 |
| 加装 AutoCAD（2024） | 重开和打印 DWG，修复授权副本 |
| 加装 SolidWorks（2025） | 建立可编辑的零件、装配体和工程图 |

先安装并登录 Codex 或 Claude Code。安装器可准备 Python 和依赖。商业软件及许可需自备。

<a id="第一次使用"></a>
## 安装三步，画第一张图

1. [下载 ZIP](https://github.com/MEspeace/CAD-Skills/archive/refs/heads/main.zip)，选择“全部解压”。
2. 双击 **`Install.cmd`**。默认给两个客户端安装六个技能。若提示已存在同名技能，按 `Y` 备份并迁移，按 `N` 取消。
3. 重新打开助手，新建会话，发送下面这句话。

> 用内置孔板样例画一张 DXF，存到新文件夹。重新打开，核对中心孔直径和外形尺寸，告诉我哪些项目还缺依据。

正确读数是外形 140 × 88 mm、中心孔 ⌀34 mm。看到 `ROUNDTRIP_OK` 表示文件回读通过。`HOLD` 表示该项缺少依据或仍有问题，暂不能判定通过。例如，孔板样例只有二维数据，无法与三维模型比对。`PENDING` 表示还在等待 AI 返回复审结果。

[只装一个客户端或一个项目](docs/INSTALL.md#clients) · [准备离线安装](docs/INSTALL.md#offline)

## 从手头的资料开始

| 手头资料 | 可以这样提要求 | 主要结果 |
|---|---|---|
| 尺寸或任务书 | 按国标画转接板，给我可改的零件和 A3 图。 | 尺寸清单、支持的原生特征和投影视图 |
| STEP 或 SolidWorks 模型 | 选好剖切位置，放大密集孔区，查有没有漏线。 | 视图、剖面、标注和打印检查结果 |
| 陌生 DWG | 找出缺线、重线和改过的尺寸文字，先列修改依据。 | 问题位置、证据和修复方案 |
| 模型和图纸 | 核对孔位、曲线、隐线和标注，按风险列出差异。 | 对应视图和图元、程序结果与 AI 复审记录 |

机械制图先确认三维结构再投影。只有旧图时，助手根据尺寸、剖面和几何关系提出候选解释。原件只读。外传资料和写入修复副本需分别授权。

## 六个技能如何分工

| 技能 | 负责什么 |
|---|---|
| [cad-plan-2d](cad/cad-plan-2d/SKILL.md) | 确定地区规则、单位、图幅、线型和标题栏 |
| [cad-designer](cad/cad-designer/SKILL.md) | 选择基准、尺寸链、剖切位置和局部放大范围 |
| [cad-draw-2d](cad/cad-draw-2d/SKILL.md) | 生成可编辑二维图，回读几何和尺寸 |
| [cad-automation](cad/cad-automation/SKILL.md) | 调用 AutoCAD 重开 DWG、打印并验证修复副本 |
| [sw-designer](sw/sw-designer/SKILL.md) | 规划特征树、驱动尺寸和装配自由度 |
| [solidworks-automation](sw/solidworks-automation/SKILL.md) | 建立原生零件、装配体和工程图，重建后核对改动 |

[14 套中英文规则卡](cad/cad-plan-2d/references/index.md)覆盖中国、ISO、欧洲 EN、德国、英国、美国和日本的机械与建筑制图。核对长度时保留原值和原单位，统一换算为毫米。

<a id="为什么还要查看打印图"></a>
## 为什么要检查打印图

凸轮轴的隐线在 CAD 里由许多短段组成。每段都从虚线的实笔部分开始，打印后看起来像一条实线。首轮程序检查漏掉了这个问题，Claude 在打印图上发现了它。重绘时让虚线连续排布，程序也增加了对纸面间隔的检查。

| 首次打印 | 重绘后 |
|---|---|
| ![隐线看起来像实线](docs/cam-before.png) | ![虚线间隔清晰可见](docs/cam-after.png) |

[工程 Token](shared/README.md)是图元、尺寸与来源文件及版次的对应记录，和大模型计费用的 token 无关。程序据此逐项核对，AI 再检查打印图块和尺寸。两项默认开启。需要人工清单时，可以说“请再给我一份人工复核清单”。

<a id="实测与使用范围"></a>
## 实测结果与使用限制

[1.8.2 绘图试验](reports/1.8.2.md)共 **36 张 DWG**。其中 **12 张**各注入 **2 处**错误，另 **24 张**作为对照。

- **检出**　程序检出了全部 **24 处**注入错误。AI 对每张错图都发出了告警，无法据此认定它单独找全了每处错误。
- **修复**　9 张错图的修复副本通过复验。其余 3 张的主图上仍有 10 条隐线难以辨认。程序回滚了修复，保留告警，并另出放大图。终版 AI 复审未单独指出这 10 条隐线。
- **对照**　24 张对照图中，6 张因原有的打印可读性风险被拦下。几何和文字检查没有产生额外告警。

[SolidWorks 试件](reports/tree-1.8.2.md)中，53 张草图达到完全约束，两个装配体共恢复 20 个配合。[1.8.3 安装验证](reports/1.8.3.md)覆盖双客户端、离线安装、原生接口编译和回滚。

### 使用限制

- 输出供评审，不能代替工程师校核和签发。材料、公差和表面要求须由用户提供。
- STEP 特征重建只支持部分结构，无法还原原始设计历史。
- 原生形位公差框和装配明细表的[实测范围](cad/README.md)为 CN-M、毫米、A3 横向。
- 建筑配置 EN-A、DE-A、UK-A 仍需核对项目适用的标准版次。

## 文档

[文档索引](docs/README.md) · [法兰示例尺寸](examples/flange-cn.txt) · [法兰出图脚本](examples/flange_a3.py)

[二维绘图与建筑](cad/README.md) · [SolidWorks 使用说明](sw/README.md) · [审图命令](cad/cad-draw-2d/references/review181.md) · [全部报告](reports/README.md) · [版本记录](CHANGELOG.md)

<a id="contributors"></a>
## 项目开发

CAD Skills 由 **[mespeace](https://github.com/MEspeace)** 开发，**Claude** 和 **Codex** 协助。

[Delancy 来源与许可](cad/ATTRIBUTION.md) · [CAD 许可](cad/LICENSE) · [SolidWorks 自动化许可](sw/solidworks-automation/LICENSE) · [设计技能许可](sw/sw-designer/LICENSE) · [参与开发](cad/CONTRIBUTING.md)

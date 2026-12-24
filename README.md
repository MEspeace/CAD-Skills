# CAD Skills

**告诉 AI 你要什么零件，它帮你画图、建模，再检查一遍。**

CAD Skills 装在 Codex 或 Claude Code 里用。你用平常的话说尺寸，它操作你电脑上的 AutoCAD 和 SolidWorks。做出来的图纸和模型都是普通文件，可以自己接着改。

**[下载 Windows 版](https://github.com/MEspeace/CAD-Skills/archive/refs/heads/main.zip)** · [安装指南](docs/INSTALL.md) · [English](README_EN.md) · 1.8.3 预览版

<a id="从零开始画一张国标-a3-零件图"></a>
## 你这样说

> 做一个法兰，再出一张中文 A3 零件图。圆盘外径 140、厚 16。凸台直径 76、高 12。中间开 40 的孔，外圈均匀分布 6 个 12 的孔，孔心在直径 110 的圆上。

## 它画出这张图

[![连接法兰 A3 零件图，左侧剖视图，右侧端视图，右下角中文标题栏](docs/flange-a3.png)](docs/FLANGE.md)

除了图纸，还会给你 SolidWorks 零件和 PDF。这里的说法有简化，[教程](docs/FLANGE.md)里有完整的提问和步骤。

<a id="从手头的资料开始"></a>
## 还能做什么

| 你手上有 | 可以这样说 |
|---|---|
| 只有尺寸 | “按国标画这块板，给我零件和 A3 图。” |
| 三维模型 | “给这个模型出图，孔太密的地方放大画。” |
| 一张旧图 | “看看这张图有没有漏线，尺寸有没有被改过。先别动原图。” |
| 图纸和模型 | “对一下图纸和模型，哪里不一样？” |

除了中国标准，也支持国际、欧洲、德国、英国、美国和日本的制图规则。机械图和建筑图都有，共 [14 套](cad/cad-plan-2d/references/index.md)。

<a id="为什么要检查打印图"></a><a id="为什么还要查看打印图"></a>
## 画完会自己检查

有些错误在屏幕上看不出来，打印后才会发现。比如下面这个零件，右下方的弧线被挡住了，应该画成虚线，第一次却印成了实线。AI 看打印图时发现了问题，然后重画。

| 第一次打印 | 重画之后 |
|---|---|
| ![弧线印成了实线](docs/cam-before.png) | ![弧线正确显示为虚线](docs/cam-after.png) |

每次画完，程序先核对尺寸和线条，AI 再看一遍图。拿不准的地方会标上 `HOLD`，告诉你还缺什么资料。

你的原图不会被改动。需要修改时，它会先问你，再改复制出来的那一份。

<a id="需要什么软件"></a><a id="第一次使用"></a>
## 安装

你需要一台 64 位 Windows 电脑，并装好、登录 Codex 或 Claude Code。

1. [下载 ZIP](https://github.com/MEspeace/CAD-Skills/archive/refs/heads/main.zip)，全部解压。
2. 双击 **`Install.cmd`**，等它装完。如果提示已有同名技能，按 `Y` 会先备份旧的再安装。
3. 重新打开 Codex 或 Claude Code，新建对话，发这句话试试：

> 用自带的孔板样例画一张图，存到新文件夹。画完重新打开，告诉我中心孔直径和外形尺寸。

如果它回答外形 140 × 88 mm、中心孔 34 mm，就说明装好了。

**一定要有 AutoCAD 和 SolidWorks 吗？** 不一定，看你要做什么：

| 你要做的事 | 需要的软件 |
|---|---|
| 画 DXF 图纸，读取 STEP 模型 | 不用另装 |
| 生成、打印和修改 DWG 图纸 | AutoCAD，在 2024 版上测试过 |
| 做可以修改的三维零件和装配体 | SolidWorks，在 2025 版上测试过 |

[只装到其中一个助手](docs/INSTALL.md#clients) · [没有网络时怎么装](docs/INSTALL.md#offline) · [更新和退回旧版](docs/INSTALL.md)

<a id="实测与使用范围"></a><a id="实测结果与使用限制"></a>
## 准不准

我们拿 12 张图做试验，每张故意改错 2 处，程序把 24 处全找了出来。随后自动修复，9 张成功。另外 3 张因为有些虚线印出来仍看不清，程序撤回了修改并提醒人来看。没改错的 24 张对照图里，也有 6 张因为打印后可能看不清而被提醒。[试验记录](reports/1.8.2.md)

使用前请知道：

- **图纸要由工程师检查后才能用于生产。**
- 材料、公差和表面要求要由你提供，它不会替你编。
- 把 STEP 模型变成可修改的零件，目前只支持部分形状。
- 公差框和零件明细表，目前只在中国机械标准的 A3 横版图上测试过。
- 欧洲、德国、英国的建筑图规则，使用前要确认标准是不是项目要求的版本。

## 更多

[全部文档](docs/README.md) · [二维绘图](cad/README.md) · [SolidWorks](sw/README.md) · [检查图纸](cad/cad-draw-2d/references/review181.md) · [测试报告](reports/README.md) · [版本记录](CHANGELOG.md)

<a id="六个技能如何分工"></a>
<details>
<summary>里面有哪六个技能</summary>

平时不用记名字，直接说要做什么就行。

| 技能 | 做什么 |
|---|---|
| [cad-plan-2d](cad/cad-plan-2d/SKILL.md) | 选定制图标准、图纸大小和单位 |
| [cad-designer](cad/cad-designer/SKILL.md) | 决定画哪些视图、怎么标尺寸 |
| [cad-draw-2d](cad/cad-draw-2d/SKILL.md) | 画二维图，画完检查 |
| [cad-automation](cad/cad-automation/SKILL.md) | 操作 AutoCAD |
| [sw-designer](sw/sw-designer/SKILL.md) | 规划三维零件怎么建、哪些尺寸可以改 |
| [solidworks-automation](sw/solidworks-automation/SKILL.md) | 操作 SolidWorks |

</details>

<a id="contributors"></a>
## 关于项目

由 **[mespeace](https://github.com/MEspeace)** 开发，**Claude** 和 **Codex** 协助。

[来源与许可](cad/ATTRIBUTION.md) · [CAD 许可](cad/LICENSE) · [SolidWorks 自动化许可](sw/solidworks-automation/LICENSE) · [设计技能许可](sw/sw-designer/LICENSE) · [参与开发](cad/CONTRIBUTING.md)

# SolidWorks 1.8.2 · 草图约束和装配配合

**53 张草图保存重开后全部达到完全约束。** 上版欠定义的 3 张草图新增 271 个尺寸驱动。五体和七体装配分别恢复 8 个和 12 个配合。每套装配只固定底板，销和隔套保留绕轴转动的自由度。

[运行说明](../sw/solidworks-automation/scripts/tree190/refine182/README.md) · [投影差异分析](equivalence-1.8.2.md) · [本轮总览](1.8.2.md)

## 实测对象

本轮沿用 1.8.1 的四组源文件。公开样本为 [Rat Rig 400 电气面板](https://github.com/Rat-Rig/V-Core-3/blob/4f5d91f42c9a9f7ec346c73728fa6329491aad8c/cad/panels/STEP/Imperial%20Units%20%28Inches%29/400/panel_electronics_split_400_plain_top_left.step) 与 [Rat Rig 400 侧板](https://github.com/Rat-Rig/V-Core-3/blob/4f5d91f42c9a9f7ec346c73728fa6329491aad8c/cad/panels/STEP/Metric%20Units%20%28mm%29/400/panel_enc2_side_split_bottom_400.step)。Pair 来自 1.8.0 CN 配置装配 STEP，Anchor 来自本机的三销测试装配。

实测环境为 SOLIDWORKS 2025，使用 CN-M、第一角投影和 A3 图幅。

| 最终目录 | 名义零件 | 完全约束草图 | 模型驱动值 | 装配位姿 | 实际原生图 |
| --- | ---: | ---: | ---: | ---: | ---: |
| GVC210 | 1 | 3 | 97 | 0 | 1 |
| GVC307 | 1 | 2 | 216 | 0 | 1 |
| PairFinal | 5 | 20 | 53 | 5 | 2 |
| AnchorFinal | 7 | 28 | 75 | 7 | 2 |
| 合计 | 14 | 53 | 441 | 12 | 6 |

16 份工程 Token 文件分别关联 14 个零件和 2 个装配体。表中驱动值来自原生零件参数，统计范围与上版的 170 项一致。改参副本和图面标注另计。

## 改动半径后，哪些几何跟着变

自动定义接口曾对两个外框和一个内轮廓返回 0，保存重开后却仍显示状态 2（欠定义）。加入切向关系后结果相同。改用相对原点的角点 X、Y 尺寸以及圆弧半径驱动，GVC210 的两张草图分别新增 61 和 20 项，GVC307 新增 190 项。核对中同时读取草图状态、约束类型、参数可写性、原始米值及换算值，确认没有使用固定约束。

原始板件与源 STEP 的双向布尔差均为 0。在三张草图上各选一个 R01，将半径增大 0.1 mm。重开后草图仍完全约束，弦端位置、其余驱动和其他圆弧保持原值。两份改参模型与旧版比对时都触发了告警。

| 试件 | 改参前后对比 |
|---|---|
| GVC210 | 内外轮廓的体积变化正好抵消。双向布尔差为 0.62986468 mm³，40 个轮廓元素中只有指定的 2 个发生变化 |
| GVC307 | 双向布尔差为 0.31493227 mm³ |

该方法控制弦端坐标。修改半径后，若设计要求相切，需另核切向关系。特殊半圆、重复端点、任意样条和未校准姿态需单独处理。

## 配合如何响应改动

每个工位由四项配合定位。隔套两端分别贴合底板顶面和销头下端，销杆分别与板孔及隔套内孔同心。重开后逐项核对配合类型、实例身份、固定状态、位置和轴线。10 个回转件的原生组件状态为 2。

- **隔套增高 1 mm。** 两套装配中，第一个隔套的顶面和对应销都上移 1 mm，底板和其他工位保持原位。按世界坐标逐件核对，改前和改后各自与预期模型的最大双向实体差均为 0。
- **对调两个工位。** 交换 Pair 中同规格的销和隔套后，8 个配合仍可求解，5 个实体的几何集合也未改变。按实例标识比对找出了 PairP02 至 PairP05 四个错位实例，结果为 `HOLD`。
- **首次重开警告。** 两套装配均提示 32（需要再生）。在独立会话中重建后，待重建标记清除。

## 工程图如何复验

6 张工程图经过重建、保存、重开和引用检查后导出 DXF 与 PDF。工装的 13 mm 和 14 mm 厚度在主比例下纸面跨度不足 12 mm，尺寸文字改为外置后通过净距检查。两张面板的 3000 像素宽打印图与上版最终外置版逐像素一致。

24 个视图共读取 1,303 条原生投影路径。按[SOLIDWORKS GetPolylines7 数组接口](https://help.solidworks.com/2020/English/api/sldworksapi/SolidWorks.Interop.sldworks~SolidWorks.Interop.sldworks.IView~GetPolylines7.html)解码，核对本机接口、数组长度和路径数量。按视图实际比例及位置转换到纸面毫米。`final-views` 的摘要将原生模型、工程图与同批导出和读取日志关联。

隐线需结合原生显示设置、DXF 和实际打印结果判断。一次高质量 DXF 导出丢失部分隐线，已剔除该组输出。读取部分装配图的附加边计数时进程停滞，随后改为分批读取。Anchor 的两张图保留全部原生路径记录，`visible_edges` 和 `silhouettes` 为 `-1`，表示未执行额外枚举。

## 复现实验

[运行方式](../sw/solidworks-automation/scripts/tree190/refine182/README.md) · [从候选启动](../sw/solidworks-automation/scripts/tree190/refine182/upgrade182.py) · [驱动构造](../sw/solidworks-automation/scripts/tree190/refine182/Explicit.cs) · [配合求解](../sw/solidworks-automation/scripts/tree190/refine182/Mates182.cs) · [实体独立复核](../sw/solidworks-automation/scripts/tree190/refine182/verify182.py) · [工程 Token 复核](../sw/solidworks-automation/scripts/tree190/refine182/ledger182.py)

| 本机测试目录 | 内容 |
|---|---|
| `GVC210`、`GVC307`、`PairFinal`、`AnchorFinal` | 最终图模，保持同目录引用。`proof182.json`、`et-check.json`、`-tree.json`、`-constraints.json`、`-mates.json` 记录验证结果 |
| `et`、`final-views`、`final-raw` | 原生参数、视图和读取记录 |
| `arc210`、`arc307`、`stackPair`、`stackAnchor` | 半径与高度变更试验 |
| `SwapPair`、`Pair`、`Anchor`、`hq` | 错位反例、初次短尺寸试验和废弃的隐线导出 |

本轮运行目录为 `runs/1.8.2/sw`，原始试件位于 `runs/1.9.0/sw`。后处理器还从 `RunTree.ps1` 的 PanelP01 工程完整跑通一次，得到 97 个驱动、3 张完全约束草图、改参对照和视图记录。5 项单测通过，覆盖固定约束、无序轮廓、装配错配、错误配合和曲线数组异常。

三路 Claude Opus 5.6（max）分别复查约束方案、装配自由度和原生可见性。含缓存输入 22,505，输出 120,034。

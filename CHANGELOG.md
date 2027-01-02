# 版本记录

## 仓库整理 / Repository maintenance

- 归档 3 个旧版 SolidWorks 目录及 68 个历史工具，保留原有代码与报告。新增[文档索引](docs/README.md)、[报告目录](reports/README.md)与 [pytest 测试入口](cad/CONTRIBUTING.md)。三个技能入口按任务分流，原规则可从各入口查看。版本仍为 1.8.3 Preview。
- Archived 123 historical files, added documentation and report indexes, and configured pytest discovery. The three shorter skill guides link to the complete rules. The version remains 1.8.3 Preview.
- 重写 6 份 SolidWorks 手册，新增[主题目录](sw/manuals.md)和 `manual` 查询命令，一次只读一节。首页改用更直白的说法，根目录增加 [MIT 许可证](LICENSE)。
- Rewrote the six SolidWorks guides and added a [topic index](sw/manuals.md) with a `manual` command that reads one section at a time. Simplified both home pages and added a root [MIT license](LICENSE).
- 新增[斜齿轮和齿轮副](sw/solidworks-automation/scripts/gear/斜齿轮.md)原生建模，可输出工序记录。直齿轮流程不变。
- Added native [helical gears and gear pairs](sw/solidworks-automation/scripts/gear/斜齿轮.md) with an operation record for other CAD bridges. The spur gear workflow is unchanged.

- 根据一台两级减速器的建模与出图，手册新增 5 个主题：`bulk-mates`、`gear-mates`、`function`、`stale` 和 `body-pattern`。新增[标注文字与引线排错](cad/cad-draw-2d/references/dimtext.md)。只改文档，程序不变。
- Added five guide topics and a [dimension text and leader guide](cad/cad-draw-2d/references/dimtext.md), drawn from modeling and drafting a two-stage gearbox. Documentation only.

## 1.8.3 Preview · 一键安装 / One-click installation

- 支持 Codex 与 Claude Code 同时安装或单独安装。六个技能共享一套 Python、工程 Token 和原生接口。
- 自动检测环境、安装依赖和编译兼容接口。支持离线准备、更新、旧版备份与事务回滚。
- SolidWorks 矩形特征改为按端点显式设置水平、垂直驱动。保留重建与尺寸复验。
- [中文安装](docs/INSTALL.md) · [Installation guide](docs/INSTALL_EN.md) · [Test record](reports/1.8.3.md)

## 1.8.2 Preview · 人工复核按需开启

程序校核和 AI 复审随出图默认启动。需要人工复核时，使用 `--human-review` 或 `-HumanReview` 生成清单。修正了上一版将开关作用于独立审图引擎的问题。文档保留实测范围、故障数据和未解决项，合并重复说明。

Program checks and AI review run by default. Only the optional human checklist depends on the new flag. The earlier switch incorrectly disabled independent review.

上次提交 `89ab2df` 增加了 Claude 和 Codex 的协作说明。该提交中的审图开关已由本次修改替代。

## 1.8.1-local · 2026-12-24

[通用审图、自由曲面与原生特征树](reports/1.8.1.md)。按结构编制工程台账，逐尺寸和分区回执、模型空间自由配准、原生 DWG 副本定向纠错与 STEP 特征树重建。新增对 B 样条越界、相切接缝、尺寸碰线与匿名图块重编号的检查。保留待核证据和失败样本。仅本地。

## 1.8.0-local · 2026-12-24

[本轮实测](reports/1.8.0.md)。双技能接入只读优先的 MCP、原有绘图阶段检查、ET 0.1、盲审覆盖检查、原生 DWG 副本修复及回滚。修正相切边局部断线漏检和 F5 靠近轴线。留本地评审。

## ET 0.1 · 2026-12-24

增加 CAD 核验后工程快照与 SolidWorks 原生只读采集，使用外部共享 engtokens 库。[核验结果](reports/et-0.1.md)。

## 1.7.1-local · 2026-12-24

双技能机械启动配置。七个地区的 A3 板件和 A1 双销总装图已由 STEP 重开绘制并独立复核。新增原生属性图签、明细表、引线命中、尺寸链顺序、实际纸张与图框核查。详见 [1.7.1 实测记录](reports/1.7.1.md)。本地保存，未发布。

## 1.7.0-local · 2026-12-24

机械新图从重开后的实体出图。增加文字对三维、文字对图纸、图模交叉核对，校验纸图及同视图重描。STEP 导入仅核几何。SolidWorks 增加按同一板件特征清单重建原生特征与改厚度复验。详见 [1.7.0 验证记录](reports/1.7.0.md)。未发布。

## 1.6.3-local · 2026-12-24

- 新增斜向几何选视与原面清点，直斜孔混合、同轴分面及被接缝拆分的槽端有独立防漏核验。三件旧版图纸重审暂停。
- 修复嵌套填充与局部尺寸碰字，新增 PDF 留白采样。七机械配置的实际图纸和受控故障见[本轮报告](reports/1.6.3.md)。工艺要求归任务输入。

## 1.6.2-local · 2026-12-24

- 新增多向孔位、跨视图直线尺寸归属和工序附图。三向孔块覆盖毫米与英寸。自动回查 1.6.1 的 21 个候选位置。
- 检查其他原生尺寸块内部线段与数字的覆盖，修正底板第 4 页的界线碰字。详见[本轮报告](reports/1.6.2.md)。

## 1.6.1-local · 2026-12-24

- 新增机械选图、局部剖和放大判断，实测薄边阅读图和指定面真形。三种原生尺寸排法按测得的端点独立复算。修复标题栏索引冲突、英寸比例误报和公差框字高问题。
- 新增受控板件文字出图、单轴尺寸链和技术要求核对。七个机械配置，51 张复核图和 24 张故障 DWG，详见[本轮记录](reports/1.6.1.md)。

## 1.6.0-local · 2026-12-24

- 取消 1.6.0 加工特征附页的 32 条截断，增加同轴孔段和槽端坐标图、原生表格反查及逐面解析或采样证据。
- 修正共切圆柱实轮廓，新增精确射线和双级网格核查。SolidWorks 增加同轴静态配合和逐件剖面线赋角。详见[本轮记录](reports/1.6.0.md)。

## 1.5.9-local · 2026-12-24

- 增加 B/C/D 联合排版、索引与放大页独立重验、薄板连续分段、单件孔段和逐面加工登记、受限长轴断裂画法。
- 增加 SolidWorks 二级装配参数联动和原生局部剖视样机。详见 [1.5.9 验证记录](reports/1.5.9.md)。

## 1.5.8-local · 2026-12-24

- 机械 CAD 增加同一视向的 B 索引、密集区域筛选、受限局部剖切与剖面放大、纸面尺寸避让和独立实体抽样。修正近轴向平面站位。
- SolidWorks 增加原生局部视图 B、保存更新与引线间隙复核。详见[CAD 批次](reports/1.5.8.md)和[SW 批次](reports/sw-1.5.8.md)。

## 1.5.7-readability · 2026-12-24

- 增补 A3 放大分视图、纸面预检、线条复验、可缩放阅读页与原表大字阅读。保留原总图。
- 修正双孔组原生尺寸引线，复核剖切箭头，附三版 OAM189 原生结果和对照图。详见[本轮记录](reports/1.5.7-readability.md)。

## 1.5.7-local · 2026-12-24

- 增加阶梯剖、装配遮挡、三向加工尺寸清单和曲面证据。增加原生回读、缺边与虚假接缝反例。
- SW 增加等截面 STEP 重建与保存事件联动。[本轮验证与边界](reports/1.5.7.md)

## 1.5.6-local · 2026-12-24

- 修正 BridgeCN_B 全剖漏线、沉孔方向、中心标识及轴向尺寸，增加独立剖视和三向可见边验收。
- 实测七个机械配置，新增 SolidWorks 原生全剖与关联尺寸验证。旧版 1.5.5 的 CAD 同源回读不能作为验收结论。
- [本轮记录](reports/1.5.6.md) · [当前情况](CURRENT.md)

## 1.5.5-local · 2026-12-24

- 统一机械尺寸输入，创建四类原生零件、实际改参、关联视图和各版 CAD 图纸。
- 增加独立实体差、正投影、孔段、原生尺寸和打印检查。增加真实剖面错图测试及浏览器图册。
- 统一工作台、源码库、项目状态与逐版验证记录。[本轮详情](reports/1.5.5.md) · [当前能力](CURRENT.md)

## baseline-1.5.4

将既有 CAD 1.5.4-local 和 SolidWorks 生成器、校核工具导入本地 Git。详细历史参见 [CAD 更新日志](cad/CHANGELOG.md) 与 SW 联动记录。

# CAD Skills 1.5.1 · 本地验证 / Local evaluation

[运行条件与命令](../cad-draw-2d/references/production.md) · [规划依据](../cad-plan-2d/references/production.md)

## 范围与结果

14 种配置涵盖中国、ISO、EN、德国、英国、美国、日本的机械和建筑出图。每个机械配置使用一件单件和一份多实体 STEP。每个建筑配置使用一份 IFC 或 DXF。21 个文件来自 9 个仓库，按内容摘要与前几轮 4,434 条本地文件记录排重。源文件格式、单位和几何完整性经过筛选。开发与复验共用这些输入，样本不能代表普遍成功率。落选样本包括无法确定投影外廓、隐线不一致、无可用平面或引线表达不支持等情况。

| 范围 | 页数 | 视图 | 视图图元 | 原生尺寸 |
|---|---:|---:|---:|---:|
| 机械单件 | 32 | 44 | 16,579 | 101 |
| 多实体装配 | 25 | 140 | 4,019 | 133 |
| 建筑 | 33 | 44 | 4,023 | 58 |
| 合计 | 90 | 228 | 24,621 | 292 |

AutoCAD 2024 Core Console 实际出图、重开、回读及打印。图元计数保留重合次数，包含 9,821 个隐藏线图元。另检验 2,329 个文字、表格或尺寸外框，实线印迹分别在 254 dpi 图上合计采样 1,586,125 点。实线步距不超过 0.08 mm，允许相邻一像素。隐线另查空段。几何核对和打印核对都可能有共同盲区，尤其是曲线近似、被遮挡边、近邻墨迹和源数据共同错误。没有对所有线型、注记、图层或所有可能视图作数学证明。

- 机械单件共 322 个定位站、64 组孔轴及 80 段柱面。端部环带与实际面积核对后，36 段两向射线与环带均通，13 段一端有实料，14 段出现过渡或内部台阶，17 段待核。这些数值描述几何。跨度不能直接给出钻深，模型最小坐标不能替代功能基准。未分类曲面、斜孔、工艺尺寸、材料、公差和配合未自动签定。
- 多实体共 56 个实体实例和 43 个定义或子实体分组。268 对逐一计算，194 对分离、70 对接触候选、4 对有共同体积。重叠保留在原装配，分解位移只用于标识。无产品层级时按子实体编号。
- 建筑输入为 4 个 IFC 和 3 份 DXF。记录 30 个切面门窗洞口与宿主、89 组二维门扇半径或玻璃跨度、92 个墙线间隔和 14 幅详图。初次二维图层重排造成窗宽编号错配，已改用源句柄重新提取并重绘。二维图不推断洞口净高。仅覆盖选定切高、截交位置和可识别平面图元。EN、德国和英国建筑卡保留版次待核。
- 21 张额外 DWG 均删一条主轮廓并加一条错位线，保持图元总数，逐一几何核对及打印核对均发现故障。另有 357 项内存改错，包括 210 项删除、平移或替换，84 项单位、图层、尺寸和原生表格错误，以及 63 项专业登记错误。均被拦截。反例只计对应检查触发，不能据此宣称对未知工程图零漏报。

## English

The 14 profiles were exercised on seven parts, seven multibody models and seven building sources. The 90 A3 review sheets contain 24,621 view entities and 292 native dimensions. AutoCAD 2024 reopened and plotted the sheets. Checks included source comparisons, entity multiplicities, table cells, annotations and visible ink. A further 21 drawings were changed while preserving entity counts. Geometry and printed checks detected each case. All 357 in-memory mutations triggered their respective controls.

Seventeen cylindrical intervals remain unresolved. There are four component pairs with overlapping volumes. The program retains these conflicts. Building registers distinguish 30 IFC fillings from 89 observed 2D swing or glazing records. DXF window mapping was corrected by rejoining individual handles. These are local tests on selected sources used during development. They do not establish production fitness or universal omission detection.

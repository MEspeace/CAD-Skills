# 1.6.0 单件加工附页与原面追溯

适用于 CN-M、ISO-M、EN-M、DE-M、UK-M、US-M、JP-M 的单一有效实体。先核准模型、图号、版次、单位与清单，沿用[1.5.9 加工尺寸登记](size159.md)原面号。输入 STEP 的摘要、旧登记面序、类型、面积、边界和已分配的特征均需核对。模型变化后重新建立登记，不得按旧面号自动移植。

## 每个原待核面保留什么

- 记录原始面号、待核原因、旧特征号、三维包络、面域面积及修剪环。逐边保留几何类型、真实长度、邻面、是否参数接缝和五个曲线上实际点。封闭曲面的参数接缝可在环中遍历两次，不是两条物理边。EDGE 统计修剪边长时排除接缝和退化边。
- 在真实修剪域内选最多三个见证点，核实原生 UV、世界坐标与有向法向。首选参数中点及分级网格，必要时从修剪网格内部取候选。面内点只证明局部几何，不能代替整体型面精度检查。
- 柱面测量支承直径、轴向范围、轴线方向、最近主轴及倾角、修剪面积与完整侧面积的比值。CYL 表示轴向局部或修剪柱面，OBLIQUE 表示斜轴柱面。轴段不必具有完整圆周，不能据此赋予钻孔、通孔、钻深、进刀或加工方向。
- SLOPE 记录带方向平面法向、距世界原点的有符号偏距和相对最近主轴的锐角。CONE 记录支承锥面的轴、母线角对应的包含角、两端支承半径和轴向跨度。SIZE 对锥面取较大端的支承直径。识别斜面或锥面不能直接判定倒角、沉孔或配合用途。
- 对样条面保留参数次数和控制点数量；对圆环面和球面补记半径。此类曲面保持局部采样状态，不代表全局轮廓、连续性和公差均符合要求。圆环面表中 SIZE、RUN 依次展示小半径与大半径。US-M 的长度和面积分别按 25.4 和 25.4² 换算，角度均按度，数字清单统一毫米。

## 出图与验收

调用 `face160.pages(step, key, title, start, prior)`。prior 可为对应 machining159.json 的路径或已读取对象。若为空，按当前实体重建基础登记。返回页面列表和数字登记。无待核面时可为空列表；否则每件只出一张附页。与原模型同版保存页面目录中的 `face160.json`。右侧附表按图幅选择代表行，所有原待核面均保留数字记录。

左侧为选定单个面的修剪边局部正投影。纸面 LOCAL UV 指局部二维正交坐标，与数学曲面的 UV 参数域不同。它不显示完整零件及遮挡，并非工艺剖视。两条原生尺寸只标记投影外包跨度。若初选面在纸面短边低于 15 mm，先在合适的代表面中择优，允许绕局部正投影视向旋转，再按图幅和比例重建表格。比例越大，纸面摘要行数越少。无法达到最小短边时停止交付。

用本机 AutoCAD 在隔离目录生成 DWG，保存、关闭、重开，重新导出 DXF、原生数值与 PDF。先按常规流程检查传递、打印和字框。再运行 `face160.check(step, key, folders, prior)`，folders 为新增附页目录的列表。校核从原几何实体独立求支承轴、端点范围和倾角，比较实际三维边与面上同参数曲线，检查独立读取的修剪轮廓、原生尺寸和表格显示块。投影轮廓用另外一路自适应采样，逐边双向匹配，允许实体顺序或路径方向变化。不允许漏线、重线、错位、替换数字、单位错误或原面号不闭合。

## 如何读取结果

- analytic 表示解析平面、柱面或锥面得到独立几何依据。sampled 表示仅有局部与边界证据。trim_review 表示修剪边与曲面参数证据尚需复查。design_pending 单独计数，不能把解析面数当为工艺批准数。
- 边界复核限值以 1.5 倍原生边容差为基础，最低 0.00001 mm，最高 0.01 mm。投影图面复核在模型坐标下使用 0.0016 mm 路径阈值。本批将原始边与曲面参数线差超过 0.005 mm 的面列为优先复核。这些均为软件检查参数，不能直接填写生产图公差。
- 原始文件缺失、记录不一致或纸面漏项必须标为待核。重新绑定每个特征的功能基准、制造限制、材料、工具和测量条件后才可讨论生产签发。

## English

Use a single valid solid and its revision-matched 1.5.9 machining register. Keep every original pending face number, the input digest, the face and edge records and the full digital `face160.json`. Check projected trim edges, native dimensions, cell strings, image coverage and the original STEP independently. A sheet shows representative rows only. Its dimensions refer to projected spans in the local orthogonal view, not diameters, tool motion or a parameter-domain unfolding.

An analytic cylinder supplies a supporting diameter and an axial interval only. Tilt uses the nearest principal axis. For a cone report the included angle and the larger supporting diameter. Surface samples, edge stations, spline degrees and pole counts do not establish a full profile tolerance. Keep sampled and unresolved trims separate from analytic evidence. All face purposes, fits and production limits still require approved design input. No manufacturing release is granted.

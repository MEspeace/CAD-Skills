# 加工尺寸链与逐面核查 · 1.5.9

适用 CN-M、ISO-M、EN-M、DE-M、UK-M、US-M、JP-M 的有效单实体 STEP。与[原三向尺寸表](size157.md)配套使用。加工附页提供几何证据，保留独立的待核清单。项目批准的工艺与基准另行核实。

## 读图方法

- 每张 MACHINING EVIDENCE 附页显示最多 16 个代表性条目，按形状及轴向状态优先选取。每件至多 2 张。第一张页面目录中的 `machining159.json` 保存全量面号、包围范围、面积、分类和待核原因，及对应的特征编号、孔段坐标、端点与分组。模型摘要或实体拓扑改变后，索引必须重建。
- 取全局坐标轴的数值最小端为负侧、最大端为正侧。孔心 U、V 与原尺寸表方向相同，X 轴取 Y/Z，Y 轴取 X/Z，Z 轴取 X/Y。轴向起止从所在轴的最小边界量取。它们是测量坐标，不能替代功能基准。
- BORE 与 OUTER 对应完整内、外圆柱段。共轴且端位相接的段组成一条链。STEP − 或 STEP + 表示两个相邻内段的大径端朝向，STACK 为多段阶梯。OD STEP 指外轮廓变径。A、B 是两端直径，LEN 为整段壁长。左侧显示选定的轴向壁迹，圆柱段上下两条轮廓对应实际半径。链总长和端径使用原生尺寸，存在台阶时另标一端的段长。壁迹不包含周围实体，不能误作完整剖视。
- PATH 按孔的中心线判定。CLEAR 表示该中心线没有实体阻挡。STOP − 或 STOP + 表示在所示侧的壁端有直接接触的实体，可列为盲端候选。BLOCK − 或 BLOCK + 表示外侧有间隔阻挡。BLOCKED 表示两侧都受阻。CORE 表示轴心在所示范围遇到材料。OUTSIDE 表示外柱面，CHECK 需人工核实。中心线畅通不能证明刀具或孔径全通，壁长不能替代钻深，阶梯孔也不能自动确定为标准沉孔。
- SLOT 须有等径半圆柱内壁、相同轴向范围、共同的两条相对平行且相切的侧壁。A 是宽度，B 是端部中心距，LEN 为总长。拆分成多段弧、截断或拓扑关系不明的槽端留在待核项。
- CONE 显示母线夹角的两倍。SLOPE 表示倾斜面法向与最近主轴的锐角。TORUS 的 A、B 分别是小半径与大半径，SPHERE 的 A 是球半径。BOX 仅在没有其他特征时表示 XYZ 外包尺寸。锥面、斜面、圆环面与球面仍须判定其设计用途，不自动指定为倒角、沉头、圆角或配合面。
- `faces` 记录全部面，`review_faces` 与 `review_counts` 列出未归入平面站位、完整轴段或槽端的面。几何已识别仍需检查入口、表面、毛坯、材料、热处理、刀具、螺纹、尺寸公差与形位公差。US-M 图面按 25.4 mm/in 换算，登记中长度保留毫米，角度始终为度。

## 复核与保留

在绘图技能 scripts 目录调用 `size159.pages(step, key, title, start=2)`，返回页面列表和登记。每页 `build(folder)` 写新目录。使用 AutoCAD 后端生成 DWG、重开、导出回读 DXF、measured.json、PDF。先执行常规 `draft_check.check_page` 与 `legibility157.analyze`，再运行 `sizecheck159.check(step, key, folders)`，只传入按顺序排列的增量页面目录。

独立验收从原 STEP 重读实体，基于实际柱面及面积核对分段归属，以轴线与实体布尔交集判断受阻方向，另核几何角度、槽端与相邻面、实际表格显示块、壁迹及标注定义点。清单本身受核，不能用作唯一真值。页数或证据不完整、未知模型、标注覆写、几何错位、单位或印迹不符均应停止交付。结果仅供复核，不能直接批准加工。

## English

Use the additional machining sheets with the XYZ station tables for one valid solid. The first sheet folder must retain `machining159.json`, the full face, segment and review register. Up to two sheets show 16 representative entries each. Use the source digest with every face index. Axial traces represent the wall only. A and B indicate end diameters on stepped runs, width and end pitch on slots or the minor and major radii on tori. LEN is a geometric span. Signs refer to the coordinate direction. STOP indicates material touching a wall end on the axis. BLOCK indicates a remote obstruction. CLEAR concerns the centre ray only. A cone angle or slope does not prove a countersink or chamfer, and a torus does not prove a fillet.

The reader independently intersects the axis with the STEP solid and checks actual face geometry, station closure, feature membership, dimensions and native table contents. Review the plot and text clearances separately. Keep trimmed and oblique surfaces, design tolerances, tool access and process intent under review. Never infer production approval from these measurements.

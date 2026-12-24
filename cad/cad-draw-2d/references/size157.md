# 机械尺寸与曲面见证点 · 1.5.7

适用于 CN-M、ISO-M、EN-M、DE-M、UK-M、US-M、JP-M。仍使用[对应地区的项目规则](index.md)，并与[独立剖视核对](review156.md)配合。以下数值限差只用于软件复验，不能作为加工公差。

## 单实体的基准、台阶与柱面

1. 从原始 STEP 重读一个有效实体。默认以实体在模型全局坐标系中的 X、Y、Z 三个最小边界作为几何零点，记录原点和全长。先核实是否与批准的功能基准一致。
2. 对垂直于各轴的平面去重。表中 AT 从对应轴的几何零点量取，STEP 为距前一站的增量。E 表示包络极限处没有实体平面。每轴从零到总长必须闭合，续表保留绝对位置及前一站的增量。左侧各独立尺寸条标注原生长宽高和各页每轴前几个中间站。它们是等比例量距示意，不能当作零件轮廓。
3. 对完整的轴对齐圆柱面，以轴向、内外、直径和沿轴的起止位置分组。I 表示内柱面，O 表示外柱面。以全圆周和实测侧面积共同检查，截断、局部及非轴对齐的柱面不自动当作完整孔。U、V 是相对最小边界的两项坐标。X 轴组按 Y、Z，Y 轴组按 X、Z，Z 轴组按 X、Y。每一行代表一个柱面轴段，QTY 是全组数量，重复行不累加 QTY。台阶孔按同一 U、V 下的各段分别列出。FROM 和 TO 沿轴的正方向量取。LEN 为轴段跨度，钻深、切入方向及是否贯通需要另外核实。
4. 站点表每页最多 18 行。柱面表每页最多 18 个位置和 6 组，续页沿用组号和全组数量。每种尺寸组均带原生直径及轴向跨度，复核定义点、尺寸条、直径前缀、真实测量值、显示文字及打印表格的列位置。
5. 保留尺寸登记中的 review_faces、review_counts 和总面数。自动识别范围以外的自由曲面、斜孔、槽、倒角、相交孔、局部圆弧及非正交平面应按图逐面补核。不得从几何反推批准的配合、螺纹、材料、刀具、粗糙度、加工余量或形位公差。整套几何尺寸通过不能证明完整生产尺寸已签发。

## 零件和装配体的曲面见证点

- 针对实际修剪域中的非平面、非圆柱面，每个面选一个内部点。若中心点超出修剪范围，用分级 UV 采样及有界三角网格的内部候选点重试。无法得到有效点或法向时停检。
- SOLID 指实体序号，FACE 为实体内从 1 开始的局部面序号。两者和原始 STEP 摘要一起使用，跨版本拓扑索引需要重新建立。装配使用导入后的实体位置，序号不代表零件号、BOM 或配合约束。
- 曲面页使用 STEP 世界坐标，**与尺寸页的最小边界坐标不同**。NX、NY、NZ 为按面方向修正的单位法向，TILT 为法向与正 Z 轴的夹角，单位是度。AREA 为当前修剪面的积分面积。US-M 图上长度使用英寸，面积使用平方英寸，按 25.4 和 25.4² 分别换算。其他版本使用毫米和平方毫米。
- 纸面优先覆盖不同类型及不同实体，最多展示 17 个点。页面目录中的 `surface-points.json` 保留所有选中面及全局索引、实体与局部面序号、UV、XYZ、单位法向、倾角和面积。UV 使用曲面的原生参数域，不能当作长度。每个点证实局部几何，不代表整张曲面的轮廓度、平滑度或可制造性。

## 校核路径

- `size157.pages(step, key, title, start)` 与 `surface157.pages(step, key, title, start)` 返回页面和登记信息。将登记、原生回读、打印和图纸一同存档。无目标曲面可返回空页面。
- `sizecheck157.check(step, key, folders)` 从源实体的包络、平面质心及实际圆柱侧面积重新提取对应项。逐段分配唯一占用，核对各方向总尺寸、台阶链及完整柱面的坐标、直径、跨度、数量。校验时不读取生成器的预期尺寸清单。
- `surface157.check(step, key, folders)` 重读每个真实修剪面，通过底层几何面的一阶导数重算法向并核实实际曲面区域。对图上每个舍入后的 XYZ 另计算位置到源修剪面的最短距离。每个实体的归属、数量及类型均须匹配。
- folders 按纸面顺序传入对应功能各页目录。原生复核必须有重新打开 DWG 后输出的 DXF 和 measured.json。校对 DXF 表格显示块中的行列、实测单元格及实体位置。PDF 与实际打印轮廓另由常规图面检查负责。原始文件变更、页丢失、数据矛盾或单位异常必须停检。

## English

Use the selected regional card and confirm the approved datum system. For one solid, XYZ dimensions use global model minima. Each axis lists absolute plane offsets and increments. E denotes an extent without a matching plane. Cylinder rows use Y/Z coordinates for an X axis, X/Z for Y, and X/Y for Z. I and O identify internal and external cylindrical surfaces. QTY is the whole group count, repeated for each position. FROM and TO follow the positive axis. LEN is the axial span. Check access, actual drill depth and fits separately. Dimension bars are scaled measurements, not projected outlines. Review every unclassified face.

For solids or assemblies, retain one interior point on each trimmed nonplanar, noncylindrical face. The sheet displays up to 17 points. Archive the full `surface-points.json` beside the native page. Samples use **world coordinates**, unit normals, inclination to positive Z in degrees and actual face area. US-M lengths and areas convert by 25.4 and its square. Use solid and face indices only with the same model revision. Recheck point membership, derivatives, normals, native cell contents and distance to each trimmed face independently. Passing these checks does not establish the surface tolerance or authorize manufacturing.

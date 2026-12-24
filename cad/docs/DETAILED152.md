# 1.5.2 本机评测 / Local evaluation

本机使用 AutoCAD 2024。中国、ISO、欧洲 EN、德国、英国、美国、日本七套配置各生成一件机械零件、一套多实体装配和一套建筑图。共 14 个专业配置、21 个输入，地区与专业决定配置，每张图按各自样本测试。当前来源经能力筛选，从 9 个仓库选取。21 份源文件 SHA-256 互异，与前期 5,381 条文件记录排重。这只能排除文件完全相同的情况，同设计不同导出仍可能相似。独立的本机评测包保留来源路径、版本和文件摘要。未收录原始第三方模型及标准全文，外部衍生图仅限本机审阅。脚本与规则说明中英双语，图面样本使用英文。

| 项目 | 结果 | 边界 |
| --- | --- | --- |
| 正常图 | 120 张，279 个视图，20,696 个视图图元，359 个原生尺寸 | 视图统计不含图框、表格与文字。楼梯核对页仅有表格与说明 |
| 孔段 | 39 组轴，61 段圆柱，219 个平面位置 | 20 组两端开通，2 组有底，17 组需核实。未选择刀具或指定公差 |
| 物理剖面 | 59 个实体，48 个实际剖切，51 个材料区域，35 对邻接 | 253 对实体中有 9 对体积重叠候选。按模型保留，核实过盈、简化或碰撞 |
| 建筑 | 5 份 IFC，20 幅立面，9 幅补充平面，2 个空切面。2 份 DXF，30 个房间文字锚点 | 89 条门窗相关记录包含平面符号。主层洞口表不套用到其他楼层 |
| 楼梯 | 双户住宅 IFC 8970、32063 两处冲突 | 声明高差与进深约 635.66、820.21 mm。水平踏面中心实测约 193.75、250 mm。保留两组证据 |
| 反例 | 21 张主图各删除一条长轮廓并错位加入另一条，生成实际故障 DWG | 回读检出 21 张。单图打印采样检出 20 张。使用同版正常图对照检出 21 张，原图独立重打 21 张均未告警 |
| 内存注错 | 每套 22 次，共 462 次均被拦截 | 另行测试回读几何、单位、表格、填充、索引、尺寸等。非 462 张独立 DWG |

按每页设计记录核对回读图元，检查尺寸显示、图层、隐藏线、表格和填充，文字框碰撞报告无冲突。254 dpi 单图打印采样检查可见线上的 1,873,057 个位置。英国传动轴一处 92.36 mm 轮廓删除后，单图采样因附近图线漏检。508 dpi 同版对照检出 2,029 个墨迹减弱像素及 29 个增强像素。对照以该样本原始正常打印图为基准，不能用来证明设计正确。第一张视图内的反例试验有固定范围，样本有限。未证明任意输入均无遗漏或符合全部行业要求。

本版只生成复核图。欧洲 EN、德国、英国建筑版需核验适用标准版次。常规规则卡不能代替合同、授权标准原文和项目批准。复杂斜向、弯曲、局部剖切、无语义构件、精确螺纹、装修节点、结构机电协调等仍需补充依据。几何过不了核对时停止，不能补造生产或施工要求。

## English

AutoCAD 2024 generated a part, an assembly and a building set per region across CN, ISO, EN, DE, UK, US and JP. The 14 discipline profiles used 21 screened, distinct sources from nine repositories. Hash screening against 5,381 earlier entries only excludes identical files. The test package is local and separate from the skills. It contains derived review sheets, source links and hashes. Sample sheet labels are in English.

The 120 native sheets contain 279 views, 20,696 view entities and 359 dimensions. Readback checked paths, fills, printed dimension text, tables, layers and text boxes. The parts include 39 axes with 61 cylindrical spans. Seventeen axes require interpretation. Seven physical sections cut 48 of 59 solids. Nine volume overlaps need investigation. Five IFC models yielded 20 elevations, nine additional plans and two empty cuts. Two plan DXFs supplied 30 room label anchors. Two stair records disagree with measured tread spacing. Confirm the applicable EN, DE and UK building editions.

All 21 native substitution trials failed geometric checks as intended. Single-sheet print sampling caught 20. The shaft case was obscured by nearby ink. Matching baseline comparison at 508 dpi caught 21, with no alerts on 21 unchanged replots. All 462 separate in-memory mutations were blocked. This is an evaluation of selected sources and controlled changes. It does not establish universal completeness, manufacturability, code compliance or approval for construction.

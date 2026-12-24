# 1.5.2 加工与建筑复核 / Review drawing workflow

## 文件与流程

从 cad-draw-2d 目录运行。使用[上一版环境与输入约束](production.md)。原生模式需在本地构建当前源码对应的桥接程序，安装 AutoCAD 2024 并使 pdftoppm 可用。保留客户原件，输出写入新目录。确认源单位、版次、投影法、切高和地区规则，缺少项目依据时标为待核。脚本可离线运行，无指定语言模型依赖。

```powershell
python scripts/draft152.py support.step --profile CN-M --title SUPPORT --out review1 --dll native/build/CadReview14.dll
python scripts/draft152.py machine.stp --profile US-M --assembly-plane Y 12.7 --out review2 --dll native/build/CadReview14.dll
python scripts/draft152.py building.ifc --profile DE-A --cut-z-mm 1200 --out review3 --dll native/build/CadReview14.dll
python scripts/draft152.py floor.dxf --profile JP-A --out review4 --dll native/build/CadReview14.dll
python scripts/compare152.py approved.pdf revised.pdf review1/1/proof.json --view 1
```

- 草稿可省略 --dll，缺少原生表格、DWG 重开和打印检查。出图退出码 2 表示生成待核图，1 表示停止。先看 status.json，再核对 register.json、witness.json、coverage.json 及每页 proof.json 和 checks.json。compare152 的退出码 0 表示指定区域未检出变化，1 表示有变化或运行错误，查看 JSON 或错误输出区分。
- **单件**　由源面构成同轴圆柱和锥面区间。相邻端面中心及直径都吻合才接入锥面。相交需有非平行轴面共享的拓扑边。同轴有间断时拆段核对。表中 N 含柱段和锥段，FORM 为首个分类，全部分类见 forms。OPEN 表示抽查两端开通，FLOOR 为单侧实体，CHECK 为待核。ALIGN、SHOULDER、DEPTH、BREAKOUT、RECESS 等指示要复核的位置。孔轴表按未舍入值交叉核对，另选代表孔轴作材料剖面。不要把跨度当钻深，或推断螺纹、刀具、工序、公差和粗糙度。
- **装配**　C-C 页在同一坐标系内逐体剖切，用截面面积、独立交线和保留半空间消隐结果核对边界与后方可见线。相邻材料区按角度或间距区分。自动选择物理剖切面，允许显式指定法向 X、Y 或 Z 和绝对坐标，所有位置输入均为毫米。对有项目依据的纵剖例外，指定平面后可追加 --whole-body 3，编号按此版 mapping.csv。校验外圆柱轴与剖切面共面，遮挡剖面边界时停止。几何候选不足以认定紧固件、实心轴或薄肋的行业画法。未给出例外时使用物理剖切。接触和体积重叠见 witness.json。图面表格容量有限，超限需拆分。
- **建筑**　按 IFC 模型轴生成四向立面，对选定十类构件核对边界、GUID 与截切位置。主层使用给定切高或自动提议值，其余候选按楼层标高加 1200 mm 生成几何平面，双算法均空则记录无截交。门窗表只对应主平面。交叉核对直楼梯水平踏面中心间距与 IFC 属性，冲突或未解析时暂停采用该数据。分层平面 DXF 仅定位房间文字、开口和墙线，对原始文字插入点编号，不猜高程或面积。先核实轴网、真实朝向、层用途、构造节点、防火、疏散、材料和项目审查要求。
- **防漏线**　核对源截面与投影、回读路径、图层、填充边界和样式、尺寸显示、表格与打印采样。已有同版可信打印基准时，再逐视图运行 compare152。要求 A3 横向单页、相同排版和打印设置。按视图区加 3 mm 边界比较，508 dpi，灰度差超过 64 计为变化。差异需要解释，换版、驱动或抗锯齿差异也可触发。无基准时保留几何检查与单图采样，重叠线可能掩盖缺口。

## English

Run the commands above inside cad-draw-2d. Use the [environment and input requirements](production.md), build the current local bridge and create a new output directory. Native mode requires AutoCAD 2024 and pdftoppm. Omit --dll for a draft without native tables, DWG reopening or plotted evidence. Drawing exit 2 means review required, 1 means held. Inspect status, register, witness, coverage and per-sheet proofs. No language model service is required.

1. Verify revision, units, projection, cut position and applicable standards. All plane arguments are absolute millimetres, including US profiles. Printed units may be inches. Compare unrounded values.
2. For parts, align coaxial cylindrical and conical intervals, distinguish separated lugs and require shared edges for cross bores. N includes cones. FORM gives the first tag. See forms for every tag. OPEN and FLOOR describe sampled ends. CHECK requires interpretation. Inspect representative axial sections. Do not infer tooling, threads, fit, depth, process sequence or finishes.
3. For assemblies, compare C-C boundaries with plane intersections, areas and the clipped remaining solid. Verify background visibility, adjacent hatch styles and the instance list. An explicit --assembly-plane may be combined with --whole-body for a documented longitudinal exception. Check the instance ID, coplanar external axis and occlusion. Physical sections are the default. Conventional fasteners, ribs and shafts need project evidence.
4. IFC output includes four model-axis elevations for the selected classes and verified cuts at additional storey elevations plus 1200 mm. Record empty levels. The opening schedule covers the main cut. Check repeating tread spacing against declared values. Plan DXF room indexing references the original text insertion points. Do not assume areas, heights, geographic orientation, construction details or approval.
5. Check readback, dimensions, hatch patterns, schedules and print coverage. For an approved matching baseline use compare152 for each view. Compare single landscape A3 pages with identical settings. Each window extends 3 mm beyond the view. At 508 dpi, a grey difference above 64 raises a change. Zero means unchanged in that window. Inspect nonzero status for differences or errors. Printing differences can also reflect driver or revision changes. Always retain the geometric check.

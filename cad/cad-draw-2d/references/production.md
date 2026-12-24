# 1.5.1 深化出图 / Detailed drafting

沿用 [1.5.0 图面约定及环境](drafting.md)。本地运行 scripts/draft151.py，按内容分流单件、多实体和建筑。执行样例从 cad-draw-2d 目录开始。使用高级 Python 环境。IFC 还需 ifcopenshell。原生模式需要 AutoCAD 2024、已构建的 CadReview14.dll 及 PATH 中的 pdftoppm。仅执行受信任的桥接程序。

```powershell
python scripts/draft151.py housing.step --profile CN-M --title HOUSING --out check1 --dll native/build/CadReview14.dll
python scripts/draft151.py clamp.stp --profile US-M --projection third --out check2 --dll native/build/CadReview14.dll
python scripts/draft151.py school.ifc --profile ISO-A --cut-z-mm 1200 --out check3 --dll native/build/CadReview14.dll
python scripts/draft151.py apartment.dxf --profile JP-A --out check4 --dll native/build/CadReview14.dll
```

标题为不超过 26 个字符的英文短标题。可省略 --dll 进行草稿检查，此时无 AutoCAD 原生表格、DWG 和打印验证。省略投影法时机械美国、日本取第三角，其余取第一角。建筑输入可指定绝对 Z 切高，单位为毫米。未指定时按楼层候选提出切高。美版以英寸出图，几何比对始终用毫米。

## 单件

- 生成主视、俯视、右视和材料截面。按正交轴向增加孔位图、表和分栏平面位置页。表内 X/Y/Z 均按图上注明的模型最小坐标取偏移。按近边选择原生定位尺寸。未舍入值用于逐段与总长核对。超过主表容量时在专项页续列。
- 每一组正交内圆柱用 H 编号。D 是直径，FROM、TO 和 SPAN 为局部轴向两端与跨度。RAY 是中心射线判定。PLUS、MINUS 分别表示正向或负向无挡，OPEN 表示两向无挡。CLOSED 或 CHECK 必须核实。独立复核还比较柱面面积和两端各 16 个环带采样点。中心无挡不能单独证明刀具可进入，跨孔、内槽、锥底和遮挡需要工程判断。
- 逐面分类见 register.json，原始面号只对当前文件摘要有效。孔轴和面位置尺寸表均不能替代经批准的加工尺寸链、螺纹、配合、公差、表面要求和斜向特征定义。

## 装配

整体消隐后分件。XCAF 读取产品定义、实例路径和源实体子序号，再以边界、体积和质心对齐实际实体。无法唯一定位时停改。分解图将单独消隐的各实体投影分开，气泡引线指向对应实体。Q 是这一组出现次数。表内 SEE MAP 对应 mapping.csv。临时编号与文件版次绑定。单一定义含多个实体时按子实体区分，不能宣称是正式采购清单。当前受限于 A3 表格容量及最多 28 个实体。距离接近零时求交体积。重叠需核查设计意图，不能自动移件。

## 建筑

- 追加门窗索引页和墙体截交尺寸链。IFC 追溯洞口及宿主。尺寸来自洞口局部坐标下的几何范围，核对标称尺寸。底高为世界坐标标高。门窗未被所选平面切到时不进入该层表。墙体间隔按两个有实际墙线支撑的截交位置读取，短间隔可合并标注，原始分段保存在 register.json。
- 支持所列平面图层与二维图元。按原始句柄取门扇圆弧和三线玻璃组，分开记录半径与线跨度。平行梯段线只列线数、间距和总投影跨度。原始文字、填充、旧尺寸、未识别块以及仅凭图片推断的构造不自动转为新施工依据。
- 不完整的关联记录、潜在重叠以及未分类表面列入复核。绝对高度、轴号、出图单位和实际建筑轴网应由设计人核实。

## 核对与交付

使用新目录，检查顶层 status.json。HOLD 或缺报告时停交。退出码 1 表示未通过，2 表示生成复核稿。NATIVE_REVIEW 包含原生表和打印验证，DXF_REVIEW 仅有草稿。查看 mapping.csv、register.json、witness.json 及 coverage.json，每页核对 proof.json 与 checks.json。仅对受支持范围下结论，不提交失败目录的中间图。所有输出均保留工程审核状态。

## English

Run draft151.py in a new directory with the advanced environment. Native tables, DWG and printed checks require the AutoCAD bridge and pdftoppm. Source coordinates use millimetres internally. US outputs use decimal inches. The examples show the optional projection and absolute cut Z arguments. A single solid gets baseline dimensions, axial setup views and plane stations. The cylinder table is relative to model minima. The RAY field describes material along a centre ray. Check the area and annular probes in witness.json before interpreting accessibility. A span is not a drilling specification.

Multiple solids are resolved against XCAF definitions, instances and subsolids. Exploded offsets identify bodies only. Use mapping.csv for long lists. A shared volume needs design review. IFC opening tags use host relationships and local geometry. Plan-only tags describe observed swings, glazing and stair spacing. Wall transects keep unrounded intervals. Use the records above to inspect coverage. Status code 2 denotes review, 1 denotes a hold. No output certifies manufacturing, purchasing, standards or construction readiness.

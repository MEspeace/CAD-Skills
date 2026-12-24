# 1.6.3 斜向特征、自动选视与防漏 / Inclined features and verified views

适用 CN-M、ISO-M、EN-M、DE-M、UK-M、US-M、JP-M。先核任务、原始模型、单位、版本和投影约定，再运行检查。此流程处理机械几何表达。**仅当任务明确提供工艺、基准、公差或检验要求时才转写校核。** 不自行制定加工路线、选刀或给定生产参数。

## 决策

1. 从 STEP 逐实体清点全部修剪面，详见[原面清单](coverage163.md)。核对输入摘要、实体序号、原面序号和单体/组件。不可只从已登记特征反推模型应有内容。斜柱、同轴分面、局部圆角、锥面及未知面必须留在记录中。
2. 用实际共边、内外材料和端部约束识别开放孔壁、平底盲孔或圆柱凸台。只合并共边且轴线、半径及材料侧一致的片段。确认两端修剪环、平面位置和周向材料。存在倒角、圆角、侧向相贯、曲面入口或不能唯一还原的终止时，不能把名义圆柱直接认作完整孔。已证实的整圆截面可以单独表达。
3. 选择对应附页。相同支承面的一条合格腰槽和一个实心凸台优先按[槽台组合](shape163.md)处理。明确的单个孔可用 AXIAL。其余斜面按面积与视向选 AUX。端部证据不足但有完整内壁采样时，RING 只给局部截面。请求特征或预算会限制本次绘制的页数，不移除未画清单。
4. AXIAL 先画支承面真形，再过轴线和面法线作纵剖。保留后方轮廓时标 SECTION。只有材料截面时标 REMOVED SECTION。组件附页注明实体号，仅隔离该实体。整套装配仍需另做[三向投影和多段剖视](offset157.md)。若保留侧的投影无法验证，只能另作清楚标识的移出断面并保留原失败原因，不能假称完整剖视通过。
5. AUX 依目标面法向和面内方向给出修剪边界真形，并在面内选点穿过材料作移出断面。它不宣称相邻实体或整件在该方向的可见性。RING 沿轴和垂直轴各切一次，开角框只表裁剪窗口。轴向端点未知时严禁填写深度及入口。过小的支承面整面单独放大，不重复标注。章内的比例和图面阈值是本项目检查参数。
6. 用原生直线尺寸标真实直径和受支持的位置跨度。取垂直孔轴的两条真实母线为直径见证点。P、Q 是中心轴同支承面的交点，P–Q 表示轴向距离。倾斜开口会产生椭圆，长轴和轴向包围盒长度均不能代替直径或深度。P 为几何参考端，双开口时按支承面积和稳定序号选择，不代表加工方向。XYZ 为原模型坐标，US-M 用英寸。轴线图的方向、对 +Z 极角、从 +X 起算的 XY 方位角及与支承面内法向的夹角用可编辑文字表达，竖直轴方位角标 N/A。槽台页另有原生角度标注。不能将名义几何当成生产基准。

## 保存、重开与停改

- 独立重读 STEP，以另一种采样复核面边界，独立截交和材料分类复核填充与孔内外。保留后方线的页面另经可见几何双向检查。复查原生测量值、显示文字、轴线、图层、图元数量、反射和错位。重合线或隐藏线只看可见投影会漏检。
- 按实际 A3 输出检查尺寸块内部线及文字包围框、可见线迹和内环空白。带内环的 HATCH 必须按嵌套岛处理。常规 254 dpi 排除边缘及其他真实线迹后检查孔内墨点，太窄时改用 1016 dpi 局部复验。样本仍不足时拒收。保留失败副本，不用放宽阈值、删除轮廓、修改显示值等方法消警。
- 原图、局部附页及整件完整性分别记录。DRAWN 表示本次有通过检查的直接绘图记录。IDENTIFIED 表示有几何证据但未完整表达，局部截面本身不能结清整面。UNSUPPORTED 表示尚未提供可用证据。局部页可为 REVIEW，整组仍为 PARTIAL 或 HOLD。始终保留 approved=false、complete_design=false。某个模型的选视成功不能解除其他旧图的 HOLD。

## 命令

进入 cad-draw-2d，使用本机 CAD Python 环境和 Poppler。实际出 DWG 需要 AutoCAD 2024 与本项目编译的 CadReview14.dll。用全新目录。默认按评分处理适用特征，建议先查看候选，再按需运行。可以重复 --feature 指定已核候选编号，或用 --limit 限制试画数量。两者均不等于完成整件。

```powershell
python -B scripts/draft163.py part.step --profile CN-M --title TEST --out inspect --plan-only
python -B scripts/draft163.py part.step --profile CN-M --title TEST --out sheets --dll build/CadReview14.dll
python -B scripts/draft163.py part.step --out sheets --verify
```

退出码 0 只完成规划，2 表示局部复核完成但尚不具备整件签发条件，1 表示未通过或未完成。核对 inventory.json、status.json 内的 attempts、holds、pending、balance，及每个特征目录下的 audit.json。输出图在 1/native，薄面补读页在 detail/native。结合[局部图规则](expression161.md)、[跨视图尺寸归属](ownership162.md)和任务批准要求继续处理。没有证据不得补填。

## English

Use the commands above for feature planning, native export and read-only replay. Start with an independent STEP face census. Keep source identity, body occurrences and face IDs. A support cylinder alone is insufficient to classify a hole. Check connected trim patches, actual rim evidence and material on both sides of the wall. Prefer the paired slot and boss study when its constraints hold. Otherwise choose an axial cut, an auxiliary planar face or local perpendicular cuts. Record unresolved features even when a page budget applies.

A true face shows that face only. A removed section shows the material intersection only. A retained section also requires the visible rear curves. P and Q indicate axis intersections with verified planes. Axial distance, ellipse length and manufacturing depth are distinct. Angle labels in the axial study are text. True diameter and supported locations are native dimensions. Do not choose a machining route or add tolerances without task evidence.

Reopen DWG and audit visible edges, line multiplicity, hidden layers, hatches, dimensions and actual plotted voids. STEP visibility alone cannot catch exact duplicates or missing hidden strokes. PARTIAL indicates a feature study pending full review. HOLD blocks acceptance. An individual REVIEW never implies manufacturing approval.

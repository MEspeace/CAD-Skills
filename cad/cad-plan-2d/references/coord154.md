# 1.5.4 分段工艺与专业协调 / Process and coordination review

沿用[运行环境、原生桥接和验收条件](measured153.md)。以下命令在 cad-draw-2d 目录运行。先核对版次、模型坐标、输入单位及项目规则，仅处理副本。可靠依据不足时记录待核，不能替代生产批准。

```powershell
python scripts/draft154.py housing.step --profile CN-M --out part --dll native/build/CadReview14.dll
python scripts/tool154.py housing.step part tools.json tool-screen.json
python scripts/draft154.py assembly.stp --profile US-M --out assy --dll native/build/CadReview14.dll
python scripts/draft154.py arch.ifc --profile CN-A --trade hvac.ifc --trade structure.ifc --out coord --dll native/build/CadReview14.dll
python scripts/survey154.py anchors.ifc --profile CN-A --out anchors --dll native/build/CadReview14.dll
python scripts/survey154.py membrane.ifc --profile CN-A --basis requirements.json --out seam --dll native/build/CadReview14.dll
python scripts/focus154.py seam --profile CN-A --out enlarged --dll native/build/CadReview14.dll
```

## 单件与装配

- 读取 register.json 的 process。每个孔段使用本段直径的轴向探测，逐侧确认进入方向。只在正交六方向候选中计算最少覆盖数与保守伸出距离。方向数是几何下界。零件外接盒不代表真实毛坯。按先小径、后相邻台阶的候选顺序组织，缺少先决条件则暂停该项。INTERRUPTED 指孔壁中断或相交，NO AXIAL 指本段无直线入口。THRU BORE、PILOT、SHOULDER、BORE + CONE 是待核类别。
- 若有真实刀具库，使用 tool154.py 重算源几何并按允许操作、直径、刃长、外伸、刀杆和刀柄包络筛选。库为 JSON，unit 必须为 mm，source 填依据，tools 数组中每条包含 id、diameter、cut_length、stickout、shank_d、holder_d、holder_length、clearance 和 actions。所有长度为正，间隙按半径计。刀柄直线进入的扫掠延伸至零件外部。未建模刀尖、夹具、毛坯、设备行程、排屑或材料，不下发刀路、速度和进给。
- 装配检查 interfaces。对轴线重合且轴向区间有交集的内外圆柱列出候选、直径差和轴向范围。表内 N 包含局部圆柱，不能等同配合数量。按绝对直径差、区间长度和源面号排序。与真实体积相交、接触及零件版次分开看。

## 建筑与专业协调

- 主命令产生节点清单，缺少三维资料的 DXF 保留二维证据。专项命令可直接用于没有楼层平面依据的结构或机电 IFC。跨文件要求同一项目、建筑标识集合和名为 origin、geo-reference 的两个独立空间标记，坐标及旋转逐一核对。当前只支持已共坐标的模型。严禁平移到看似吻合。
- coordination 或专项 register.json 记录文件摘要、构件键、原始 GUID、缺少表示的对象、实体有效性及截面。按模型单位转换至毫米。只有边可配对且未丢面、无非流形边、通过实体检查的单一闭壳才转换成实体。开放曲面只支持相应的截线或表面测距。80 mm 是包围盒粗筛半径，不能当作设计净距。穿入宿主实体优先于命中开口。检查保温、套管和预留洞证据，缺失时保留未评估范围。
- 锚件核查与宿主的轴向共同跨度及到配筋模型的最短距离。多宿主、斜向、弯折或装配件需另查受力层与边距。容量和有效锚固长度不从跨度推算。间距取三维最短距离，最近钢筋可能在所示截面之外。
- 防水试验支持 IFC 中明确为 MEMBRANE 的 IfcCovering。项目依据 JSON 中 source 为主 IFC 的 SHA-256，seams 数组逐项给出 first、second 两个膜片的 GlobalId、axis（X、Y 或 Z）及 lap_mm。仅核对平面相接处沿约定轴的最大连续接触面跨度和穿透候选，不承诺全长最小搭接、密封或防水性能。缺层、未指定接缝、开口、短搭接、体积相交分开处理。放大命令用于支持的水平搭接或竖直吊锚局部。
- 核对来源、切面、材料及空隙边界、隐藏线、尺寸、表格和重开后的打印图。任何误差先返查输入与几何。查看 status.json、coverage.json、每页 proof.json 和 checks.json。主出图及 survey 退出码 2 仅代表生成待核图，1 为暂停。未提供 --dll 时未执行 DWG 重开与打印。

## English

Run the commands above from cad-draw-2d using the [local prerequisites](measured153.md). Work on copies. The main and survey commands return 2 for review and 1 on hold. Native checks require the compiled local bridge. Read status, coverage, register, sheet proof and readback checks.

1. Access is measured separately for each cylindrical span and its own diameter. The smallest set of signed orthogonal approach directions is a geometric lower bound. Shorter envelope reach breaks ties. Review pilot and shoulder dependencies, interrupted walls and inaccessible segments before process selection. Assembly interfaces list coaxial candidates, including partial cylinders. Nominal gaps do not imply a fit.
2. Supply a millimetre tool list with source, unit and tools. Each item needs id, diameter, cut_length, stickout, shank_d, holder_d, holder_length, clearance and actions. Test the swept shank and holder against the finished part. No fixture, stock, tip shape, materials, feeds, toolpath or machine limits are assumed.
3. Federated IFCs must share a project, building IDs and consistent origin and geo-reference markers. A broad-phase 80 mm box search is a software filter. Test actual distances and solids. Service overlap takes priority over an opening hit. Open surfaces cannot establish solid clearance. Check insulation, sleeve, structural layer and interface details separately.
4. Anchor overlap span and nearest reinforcement distance are geometric observations. Capacity remains unassessed. For identified membrane coverings supply the primary SHA-256 in source and an array of seams with first and second GUIDs, axis and lap_mm. A planar contact span is not proof of sealing or full joint continuity. Keep unresolved items open.

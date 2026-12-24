# 斜面腰槽与圆柱凸台 · 1.6.3 本地复核

适用条件为已有可信 STEP，需识别任意空间方向的平面支承、平底或贯穿直腰槽以及实心圆柱凸台，并出一张辅助真形复核页。先读项目地区卡和可读性要求。模型内局部识别不要求模型参数、先验零件族或历史特征树。

## 识别与选面

1. 在各实体的实际平面上枚举内部修剪环，按邻接关系取侧壁，检查圆弧中心、半径、圆弧扫角、平行直段和两端相切。仅圆形内环不足以断定凸台。检查曲面方向、开口位置、同轴墙、端面、材料和有限深度。
2. 直腰槽两端是等径半圆，直边平行且真实侧壁等深。盲槽需要完整平底和底后实体，贯穿槽须有相对的出入口。圆柱凸台需要凸出的实心材料、外圆柱和未穿孔的平顶。环形台、斜底、锥度、圆角破坏特征边界、孔槽相交或证据不足的候选列入待核。普通圆孔另走孔壁流程。未识别不等于没有特征。
3. 输出全局毫米坐标、支承面编号、端面、侧壁、槽长向、直径或宽度、端到端总长、深度或高度。U 取支承面长直边的确定性方向，V = N × U，N 为支承面外法向，P0 为局部外接矩形左下角。没有直边时采用确定性参考轴。P0 不一定是毛坯上的物理点。该局部坐标系是复核基准，功能定位基准须由设计方指定。
4. 位置按各自中心对 P0 的 U、V 坐标标注。俯向法线的真形中，凸台顶底圆同投影，不能多画一圈。穿双方中心的 A-A 仅表达切到的材料，为移出断面。另将腰槽沿自身轴转正，以原生圆弧和直线标注全长及宽度。断面标注槽深、凸台高度和直径。倾角相对全局 Z，槽方向相对局部 U。图内同时列出世界坐标及法向向量，不以倾角代替完整方向。接近平行时角度图可用标记的互余基准，钝向可用负 Z，须看清图注。

## 运行方式

从 cad-draw-2d 目录运行，依赖项目 CAD Python 环境、Poppler、AutoCAD 2024 和受信后端。识别和原生出图分开使用两个新路径。

```powershell
python -B scripts/shape163.py part.step --recognize-only --out labels.json
./native/build.ps1 -OutDir ./build
python -B scripts/shape163.py part.step --profile CN-M --plane 1 --title SEAT --dll build/CadReview14.dll --out seat-review
```

`--plane 1` 只作示例，实际取 labels.json 所列的 plane。单一合格组合时可省略该参数。识别入口 `shape163.recognize(step)` 返回 features、holds、sha256、approved 等字段。识别可遍历多个实体，当前自动出图限单实体、同一外露支承面上一对通过检查的槽与凸台。多候选跨面时显式选面，同面有多个目标或其他未解决的内环、截面不完整、尺寸无法避让时停绘。

实际 DWG 见 native/sheet.dwg。回读用独立的全实体网格投影、原曲面测量、穿壁材料分类和实体与平面的布尔交集，核对原生尺寸定义点、实测值及显示文字。角度原生接口的测量值为弧度，DXF 度数与显示值另查。单位采用真实 25.4 mm/in 换算。识别成功退出 0，复核完成退出 2，失败保留 HOLD。只供复核，不签发制造。

## English

Scan actual STEP support wires and adjacent trimmed walls. Distinguish a constant-depth obround slot from a solid cylindrical pad using orientation, material and termination evidence. A split arc is only usable when the shared circular support and wall geometry remain consistent. Keep candidates with intersecting, tapered, pierced or ambiguous walls on hold. The local U,V,N frame and its support-box origin P0 are review references. Do not infer a functional datum or tolerance. The drawing command accepts one selected support with one verified pair on a single solid. Confirm the face number from recognition output. View 01 is the normal projection. A-A is material only. View 03 sizes the true slot. Read the angular reference signs and world direction table. Independent checks cover STEP geometry, the section area, projection paths, native dimensions and the printed PDF. No manufacturing release.

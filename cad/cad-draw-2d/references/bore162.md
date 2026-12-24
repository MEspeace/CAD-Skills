# 1.6.2 多向孔位与尺寸归属 / Multi-axis hole locations

适用七机械配置，单个 STEP 实体，可信的原生底稿与同一版本的加工登记。先按[机械表达](expression161.md)校核可见性、剖面和密度，保留原图和已核的[全量登记](production160.md)。新套图补位置，不取代原有剖视、技术要求及设计批准。图纸尺寸不得从像素测量。

## 实施顺序

1. 核对来源、配置、投影、单位和实体数。按已核底稿的 u、v、n 确定正、俯、右视的坐标。取与孔轴平行的观察方向，逐页写清向右、向上的带符号模型方向。输入 STEP 统一用毫米，US-M 的 DWG 及图面表值只换算一次。德语小数逗号。
2. 仅接收经 STEP 复核的 X、Y、Z 直圆柱内壁和成对槽端。按孔轴和真实横纵坐标归并位置相同的名义中心。每个同轴阶孔只引出一次中心号，但所有圆柱段分别保留直径、轴向始端和终端。图面 D/W 为直径或槽宽，轴向值从模型最小端量起。不得用壁段长度推断刀尖钻深、贯通状态或螺纹。视向背面的孔也要保留隐藏线和轴向记录。
3. 同一孔向内的同行或同列名义中心可共用位置尺寸。按真实位置而非显示后数值判断。不同轴向、实体、工序、基准要求或偏差不得只凭位置相等合并。如果有单独控制要求，保留已批准的直接功能尺寸和公差，改用[尺寸链](chain161.md)、[跨页归属](ownership162.md)及[工序规则](process162.md)逐项判定。此入口不承担这些生产要求。
4. 可指定已通过验收的 1.6.1 套图作为 B 图。只有能从原图读回、且原链连通的站位才沿用。孔位表 H、V 分别给出横向和纵向位置的归属。B 指原图，数字是本件孔位套图的局部页码。无 B 图时完整分配位置。不要以整册页码代替本件页码。
5. 每页至多四个中心，最多十条段记录。密集槽端优先错页，保持整幅投影。需放大时另按[局部图规则](expression161.md)处置。当前最多 99 个中心。优先从图面坐标较小端的投影外廓引出，箭头过短时可改从另一极端引出。显示读数可以是从另一端量取的距离，须用引出端点反算模型坐标。外廓极端只作名义几何见证，不自动作为加工基准。
6. 先估算各层数字宽度，若外层界线可能穿过内层数字，尝试调换内外层和左右侧。重开后检查实际文本框、另一尺寸块内的 LINE、外形和注释。纸面 0.14 mm 的检查带、分页上限和近距判据均为本项目筛查设置。不得靠删线或覆盖尺寸值通过检查。
7. 必须按重新读取的 DWG 数据、实际测量表、再生表格文字和 PDF 核验。包括每条真实/隐藏路径及重数、中心十字、引线落点、孔轴、每一段的直径和起止、实际尺寸见证点、唯一归属、引用目标和旧版待核清单。只在所有条件满足后进入 REVIEW，approved 保持 false。拒绝错误单位、近重合而不可判、跨版、重复或遗漏。不得把没有证据的孔、斜交孔壁、投影不唯一的孔或装配结构视为通过。

## 运行

AutoCAD 2024、项目依赖、Poppler 和本机后端。进入 cad-draw-2d，按[加工登记](production160.md)生成 review160，按[紧凑图](expression161.md)生成 compact。以下命令分别出图和只读复核。未使用原图 B 时两次都去掉 --base compact。需要新目录，已有文件不覆盖。

```powershell
python -B scripts/bore162.py part.step review160/master review160/sizes/1/machining159.json holes --base compact --dll build/CadReview14.dll
python -B scripts/bore162.py part.step review160/master review160/sizes/1/machining159.json holes --base compact --verify
```

读取 holes/audit.json。summary.new 是新增原生尺寸数，inherited 为沿用的唯一站位数，links 为本次不必另标的轴向需求数，包含 B 引用和同一套图内的复用。previous 是在旧版明确待核的站位中本次核回的明细。没有原图时 previous 应为空。检查失败的中间产物不得合并到正常图册。

## English

For a verified single solid, map each supported axial bore or paired slot end onto the true face-on projection. Keep signed screen directions and the physical units of the sheet. Preserve each cylindrical wall segment even if the centre is shared. The table shows diameter or width and limits from the model minimum along the stated axis. It does not authorize drill depths or tolerances.

Assign one nominal owner per axis and coordinate within a bore direction. H and V are owner sheet references for horizontal and vertical locations. B points to the independently verified base drawing. Match witness points in model space. Equal displayed numbers alone do not identify duplicates. Process, datum or tolerance requirements must be handled separately. Group nearby leaders on different pages when necessary. Try both dimension lanes, then inspect the actual dimension block strokes against the plotted text bounds.

Run the commands above with a fresh output directory. Omit --base in both commands if starting without the overview. Recheck the original STEP and master, visible and hidden curves, all wall intervals, centre marks, leaders, real dimension endpoints and references. Limit use to nominal review. Arbitrary oblique bores, intersecting walls, design approval and production capability are outside this test.

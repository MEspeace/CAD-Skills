# 1.6.0 机械制图 · 加工几何核对

覆盖七个机械配置。使用前确认委托方给定的版次、投影、纸幅和单位。按[联合排版](multi159.md)完成三向投影、剖切证据和可读性核对。若有多实体外圆柱投影重合，按[圆柱相切轮廓](gap160.md)启用 --tangent-check。不能用简单线条加粗、放宽距离或无条件改实线消除报警。

- 单实体先建立[特征与面登记](size159.md)。每页至多 16 条，本版将全部识别条目分页，原生表格、保存在 DWG 中的实际显示块和独立 STEP 逐项比对。加工页显示的是几何证据，未提供的设计依据不得猜测。
- 其余面逐号执行[曲面、锥面和修剪边界补证](size160.md)。严分解析支承面、局部采样、待核修剪和制造批准。局部参数一致不足以证明全域曲面公差。
- 轴向定位图按每个直圆柱壁段和槽端各列一行，公用中心使用同一页内编号。换页后编号重置，特征号和分段号在该零件内有效。I 表示内壁，O 表示外壁，SA 和 SB 是同一槽的两个端心。D/W 为直径或槽宽，跨度是几何壁段长度，不能代替钻深。
- 坐标从全局 STEP XYZ 最小端算起。正向轴为 X、Y、Z 时横纵坐标依次使用 YZ、XZ、XY，图中向右和向上另标真实方向。模型坐标参考不代表功能基准。美制图面原生长度为 in，登记统一 mm，角度为度。德制页面使用小数逗号。
- 定位图须核实每个编号与中心、指引线、坐标、方向和真实投影。两孔数量相同也不能据此判断位置正确。逐段比对直径、始端、终端和长度。每个模型特征仅能被一项对应记录认领。读回与复算不一致、文字遮挡或没有清晰引线位置时，停止交付并保留证据。
- 先打开总图和分视页确认方向，再查局部区、尺寸及加工链、面补证和坐标图。细长零件若有展开页则核对连续性。长轴的省略另按[断裂规则](shaft159.md)。多实体目前仅统一出图、校核剖面和实体清单，不能把组件外廓等同为构件加工图。

## 运行

从 cad-draw-2d 目录执行。需要 AutoCAD 2024、对应的本机后端、项目 CAD Python 依赖和 pdftoppm。提供全新的输出路径，使用可信 STEP。可以用 --route 指向已审核并与源摘要对应的切位 JSON，也可用 --variant 和 --legs 选择自动提案。确需补查圆柱共切边时加 --tangent-check。

```powershell
./native/build.ps1 -OutDir ./build
python -B scripts/draft160.py part.step --profile CN-M --projection first --title PART --dll build/CadReview14.dll --out review160
```

状态码 2 为 REVIEW，1 为 HOLD。查看 status.json。master、joint、full、sizes、face、maps 和 tiles 按适用性输出。1.5.9 的待核面编号复验使用 face160recheck.py，保留旧 STEP、清单、版次和摘要。工艺路线、设计公差、材料、毛坯及配合需要批准文件。

## English

The command above creates a local mechanical review in a fresh folder. Use a trusted model and the approved projection. Consult the [multi-view workflow](multi159.md), [surface checks](size160.md), [shaft breaks](shaft159.md) and [tangent outlines](gap160.md). Keep each full cylinder interval and slot end separately, reconcile physical start, end, diameter, length and centre against STEP, and verify native text and table blocks after reopening. Model minima define the coordinate system only. Use 25.4 mm/in for US drawings, degrees for angles. Treat analytic surfaces, sampled patches, trim alerts and process sign-off separately. Exit 2 indicates review, 1 indicates hold. No manufacturing release or automatic functional datum selection.

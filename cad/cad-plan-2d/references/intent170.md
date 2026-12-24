# 1.7.0 依据原文分别复核模型与图纸 / Independent checks from the original brief

适用范围是[受控板件文字](brief161.md)中的单一矩形板。支持 CN-M、ISO-M、EN-M、DE-M、UK-M、US-M，以及明确给出的 `first` 或 `third`。工况限通孔、正面平底盲孔、正面柱形沉孔加通孔、水平或竖直圆端通槽、贯穿角阶与矩形边缺口。材料、螺纹、配合、公差、倒角、弯板或附加工序等未支持条件应停下核实。不能把不理解的词删除后继续。

## 输入与独立性

1. 留存用户实际交付的 UTF-8 原始文字。调用 `intent170.read_source(text, key, projection)`，检查板形、长宽厚、单位、毛坯左下原点、原句序号、展开后数量和关键尺寸。单项可指定 mm、cm、in。英寸按精确比例 127/5 mm 换算。圆端槽给端到端总长，边缺口的深度在板面内。切掉左下角必须明确使用毛坯或外接矩形原点。
2. 在 `cad-draw-2d/scripts` 中分别调用下列入口。两条验收路径都从传入的原文重新读取，使用同一个独立文本读取器，不调用生成器的解析函数。不要把生成用的 `spec.json`、设计程序输出或 `proof.json` 当作验收依据。对手工改写过的文字，应再核对用户原稿与传入文本是否一致。
3. `request_sha256` 对调用时的字符串字节计算，推荐从 UTF-8 文本读取后统一处理首尾空白。复核前后保留模型和回读文件摘要。两边分别通过后，再确认两次请求摘要与同一份原文一致、配置和版号一致，并对照文件间的实际几何。图签摘要前缀本身不证明图模一致。

```python
from pathlib import Path
import intent170

text = Path("original.txt").read_text(encoding="utf-8-sig").strip()
key, projection = "CN-M", "first"
source = intent170.read_source(text, key, projection)
physical = intent170.model(text, Path("plate.step"), key, projection)
sheet = intent170.drawing(text, Path("page"), key, projection)
```

## 模型路径

只读取指定 STEP。坐标原点取未切除毛坯下底面的左下角，前面为 Z = 厚度，正面切入朝负 Z。核对实体、壳、原点、外包络、面类型、实际平面边界和圆柱壁的轴位、直径、轴向范围与总面积。同一支承面被接缝拆开时合并面积核算，不用圆柱面片数代替孔数。

由各特征分别推导前后端面剩余面积、孔底圆盘、阶肩圆环、槽端半圆、槽侧直线与直壁尺寸。检查若干材料点的实体或空腔状态，并独立比较总体积和质心。额外实体、未解释的表面、错面开孔、超范围或缺特征均拒收。模型路径不能验证图纸采用的投影法或纸面表达。

## 图纸路径

只读取 `page/native/readback.dxf` 与 `page/native/measured.json`，不启动 AutoCAD，不打开 STEP。输入必须来自对应的原生文件保存、重开及重新测量。实体或文字修改后，旧回读证据须作废。此入口不自行证明任意给定 DWG 与这两个文件的出处一致。

- 逐项核对原生表格的语义数据、再生的表格文字及位置、实测清单和原文。核对 F 编号、孔数、展开后的每个坐标、偏移和深度。表中 A、B 的含义按类型区分。德国版使用小数逗号，美国版核对英寸文档和毫米实际量。
- 正视图逐一核对原生圆、圆弧、槽边和外轮廓。由原文推导俯视和右视外形、可见边、孔壁、孔底、沉孔肩线与遮挡关系，按方向核查缺线、多线及重描。投影上重合的特征仍须在表和正视图中分别有依据。
- 核对三条原生外廓尺寸的真实界线落点、测量、单位倍率和显示文本。孔槽坐标来自原生表和几何，不能把它们计为额外的原生尺寸。核对 1.7.0 新版的侧视孔轴。旧版 1.6.1 回放须单列，其原版没有这项要求，`geometry.edge_on_axes` 会明确标识。
- 支持项目现有 A3 排布。图签显示版本从 `revision` 返回，指定新版时必须另核 `revision == "1.7.0"`。原生打印、跨图模一致性、技术要求与视觉可读性还需其他检查。

两路有矛盾均抛出 `ValueError`，应保留原证据并暂停。成功只表示受控范围可复核，`status` 为 REVIEW，`approved` 始终为 false。表中声明深度与侧视图吻合不能证明实体内部确实贯通。单个投影可能遮挡另一特征。两路共享文本读取器仍有共同误读风险。

## English operating notes

Use the original UTF-8 text and an explicit regional key and projection. The reader covers a rectangular stock plate, a stock lower-left datum, per-value mm, cm and inch units, positive-axis pitch patterns, through holes, front flat-bottom blind holes, front counterbores over through holes, horizontal or vertical obround slots by overall length, through corner steps and rectangular edge notches. Stop for missing qualifiers or unsupported conditions. Quote a stock datum if the lower-left corner is removed.

The model observer opens the STEP only. It checks body and shell counts, bounds, axes, cylindrical coverage, stock faces, straight walls, floors, material probes, volume and centroid. The front plane is at the positive thickness coordinate. The drawing observer opens the reopened DXF and native measurements only. It checks document units, table contents and displayed cells, visible and hidden projected edges, circular entities, geometric locations, witness points and measured values. The ordinary three dimensions describe overall stock size. Feature data are tabular. Legacy 1.6.1 playback does not require the new edge-on centrelines. Enforce the target revision separately.

Neither observer uses authoring specifications or planned drawing geometry as truth. Both share the independent text reader. Preserve the original request, review any transcription, verify provenance and compare the actual model and drawing separately. Reject errors instead of voting. REVIEW does not approve production, and a drawing cannot prove the state of the actual solid.

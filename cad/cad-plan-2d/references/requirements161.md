# 技术要求与加工依据 · 1.6.1

**先分清几何、设计授权和制造验收。** 位置和形状可从原模型复算。公差、配合、螺纹和工艺值必须来自项目提供的有效依据。未能确定授权时，允许继续交付几何复核和待确认清单，不得把候选要求画成生产指令。

## 何时标注

| 项目 | 启用条件 | 必查内容 |
|---|---|---|
| 配合 | 装配接口和孔、轴两侧均有依据 | 标明角色、作用长度、共同公称直径与各自上下极限。按最小孔减最大轴、最大孔减最小轴算直径间隙。明确声明配合意图与允许区间。径向链需显式除以二 |
| 形位 | 有目标要素、功能基准、符号、区带和材料条件 | 优先原生框，逐格回读。先验证基准存在且指向正确对象，不能用全局坐标自动充当设计基准。该试验仅覆盖面 B 对平面 A 的平行度，两平面区带、无修饰 |
| 表面 | 作用面、参数种类、单位、上限和工序时点明确 | Ra 与 Rz 分开，禁止从材料、配合等级或模型光滑程度猜测。该分支用面索引和表内文字，未自动生成完整粗糙度符号 |
| 倒角 | 已核实入口侧、计量方式、角度、长度和数量 | 对照圆锥和相邻圆柱交界。一个入口倒角不得扩展为全周通用去锐边。当前图示为 45° 等腿倒角 |
| 螺纹 | 图样或技术协议明确公称、系列、旋向、公差类、螺距及完整牙长 | 先确认模型表达底孔、小径还是大径。分别验证通盲、底孔直径、实体钻孔深度和退刀余量。用数量和孔位核实全部目标。底孔模型不能证明已加工螺纹 |
| 工艺 | 材料、热处理、涂层和最终状态来自同一有效工艺记录 | 不得从材料或外观推导硬度、磨量或涂层。当前仅接受经复核的结构化材料和最终工序简注，数值类要求另设字段 |
| 尺寸链 | 参与尺寸、符号、限值和封闭项都明确 | 用极值组合独立复算封闭项，避免重复驱动。该例右边距仅为总长减左边距减两孔节距的参考项 |

## 资料入口和停止条件

1. 由负责人明确图号、零件号、模型、配对件、批准版次及各条款适用范围。把来源及原始条款与短号绑定。受信摘要须由受控清单独立取得，不能接受待审文件自报摘要作为批准凭证。模型或条款变化要重新核实。签批真伪与标准版权不由本工具判断。
2. 当前专用模板接受原点对齐的矩形板、中心通孔、单侧入口倒角、横向一对等深底孔和一根共轴销。试验样件的盲孔底部按平底处理。只在已明确授权的范围内运行。资料缺失、来源冲突、模型不符、设计区间冲突、模板不支持的特征或混用单位时停止相关附页，在报告中记录原始错误码。
3. 进入 cad-draw-2d 目录，先按 1.6.0 流程构建 AutoCAD 2024 本机后端。输入目录含 plate.step、pin.step、release.json 和 card.json。A3 附页由图号、依据号、版次、模型和条款摘要索引。可用脚本生成单独的合成试验输入，再与正式资料隔离。
4. 圆柱与平面、板厚、位置、体积和销配合跨度从 STEP 复算。出图后必须运行独立校核，从原生测量、显示块文字、表格、框格、指引线、断面和打印图核对。美国版几何和公差框以英寸表达，体系统一到毫米再核。技术表头明确长度毫米、粗糙度微米。德制图面使用小数逗号。复验成功也仅为 REVIEW。
5. 在 cad-draw-2d 目录执行，使用未占用的输出目录和独立批准登记。下列变量约定由调用方提供。合成数据仅供离线回归，无法用于生产决策。

```powershell
python -B scripts/requirements161samples.py "$Trials"
python -B scripts/requirements161draw.py "$Case" CN-M "$Out" "$CadReviewDll" "$TrustedDigest"
python -B scripts/requirements161check.py "$Case" "$Out" CN-M "$TrustedDigest"
```

## Evidence-based technical notes

Use a separately pinned approval record, drawing revision and hashes of both STEP models. Attach each clause to a named target. Recompute diametral fit bounds and the dimensional closure from interval endpoints. Verify the datum, surface identifier, chamfer edge, pilot-hole representation, thread depth and process stage. Do not turn a nominal diameter into a tolerance or a tapping specification. Missing, ambiguous, stale or incompatible requirements stop the affected sheet.

The supplied template is limited to an aligned rectangular plate with one central through bore, one 45-degree entry chamfer, two pilot holes and a coaxial pin. Reopen the native file and compare the displayed frame, dimension text, cell order and section geometry against independent evidence. The synthetic cards are regression fixtures. Results remain in review status.

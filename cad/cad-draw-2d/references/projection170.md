# 从 STEP 回读倒推三视图 · 1.7.0 本地版

本页仅适用受控板件。毛坯是轴对齐矩形，左下后角为模型原点。正面朝 +Z，切除特征由正面向 −Z 进入。覆盖贯穿矩形切角、边缺口、贯穿圆孔、平底盲孔、通孔平底沉孔及 X/Y 向的圆端贯穿槽。不接受自由曲面、倒角、侧钻、相交通道或来自反面的切除。附加材料、公差、刀具和加工顺序按任务依据另行处理。

## 绘图顺序

1. 保存建成的 STEP 后重新读取。投影入口 `projection170.views(step)` 只接收 STEP。用真实 3D 隐线消除的可见边和轮廓线生成三视，保留主视原生 CIRCLE、ARC 和开口直边。沿视向退化为直段的孔壁、平底及沉孔肩单独投影。先合并同类线，再从虚线中减去与实线共线的部分，不以实线缓冲带截短相接虚线。
2. 主视从 +Z 看向物体，图右与图上分别为 +X、+Y。俯视从 +Y 看，图右与图上为 +X、−Z。右视从 +X 看，图右与图上为 −Z、+Y。第一角的俯视在下、右视在左，第三角相反。用文字中已确认的投影法和机械配置。仅 US-M 使用英寸出图，所有几何证据统一换回毫米，25.4 mm 对应 1 in。
3. 用实体的实测包络构造毛坯并减去实体，逐个测量移除体的范围、圆柱墙和体积。每个编号必须恰好对应一个切除体。名称、数量、位置、深度或槽总长不一致就停止。实测几何决定定位、轴线和轮廓，原文只供要求核对、特征编号及表格。编号不得更靠近其他候选。侧面轴线共站时合并，实线或虚线与轴线重合时保留轮廓。
4. 从零绘图沿用 `brief161.py`。已有受控请求字典可直接调用 `projection170.export(req, step, page, title, dll)`，其中 page 是一个尚不存在的输出目录。旧入口 `brief161draw.prepare` 和 `brief161draw.export` 委托同一实现。版签为 REV 1.7.0。独立复验用 `projection170.audit(step, page, key, projection)`，也可将 page 的父目录传入。key 如 CN-M，projection 为 first 或 third。

## 独立校核

- 从原 STEP 的前后端面修剪环、圆柱墙和底面重建核查依据。侧视按各区间最靠近观察者的深度变化区分可见肩线与背面缺口。实线和虚线分别双向检查，另查重合线、错误线型、其他图层侵入和虚线节距。圆和半圆必须是原生对象，半圆的端点、半径相同仍要检查弧中点和扫角。
- 由 AutoCAD 重新打开 DWG 后读取 native/readback.dxf 和 native/measured.json。几何核对不使用请求、绘图程序的候选图元或 proof.json。核对三个外廓尺寸的测量值、界线支点、显示文字、单位和覆盖，核实实际显示的特征表、各编号相对实体的归属、轴线支撑和视图标题。
- 若有 native/sheet.pdf，以独立 STEP 轨迹在 254 dpi 的 A3 横向页面检查实线和虚线留白，结果见 step_plot。无 PDF 时 plot_checked 为 false，仅用于几何排错。正式复核必须另过输入意图、文件来源、原生表格、标记碰线和实际 PDF 检查。任何失配须 HOLD，保留原文件和具体证据。REVIEW 仅供复核，不能作为制造放行。

## English

Use this route for one axis-aligned plate with disjoint front cuts only. It supports rectangular through edge cuts, through holes, flat blind holes, through holes with a counterbore and axis-aligned through obround slots. Reopen the saved STEP before projection. The visible and hidden curves come from the solid. Retain native circles and arcs and resolve only coincident hidden support. Measure each removed volume against the stock and bind each feature identifier to exactly one measured feature. Use +Z for front, +Y for top and +X for right. Verify first- or third-angle placement and a physical conversion of 25.4 millimetres per inch for US-M.

Call `projection170.export(req, step, page, title, dll)` for a new page. Run `projection170.audit(step, page, key, projection)` on reopened AutoCAD evidence. The independent check reconstructs trimmed boundaries and wall depths from STEP, examines foreground depth changes, and compares both line classes, true arc midpoints, the displayed table, identifiers, centre lines and native dimensions. A printed PDF is required for review. The audit samples its own reference paths against the PDF when available. A geometry pass alone does not clear a changed requirement, text collision or missing PDF. Unsupported geometry and ambiguous evidence require review.

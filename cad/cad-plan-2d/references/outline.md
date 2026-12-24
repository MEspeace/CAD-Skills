## 轮廓完整性 / Outline completeness

1. 先从批准的模型、原图或独立尺寸表确定应有的可见边，保存来源、视向、范围和单位。禁止把待验图元列表或输出 DXF 自身当作独立依据。剖面材料边界与切面后方可见轮廓必须分别检查。每个孔口、端面、槽口、台阶和转折处都要按观察方向判断，不能按闭合轮廓机械补线。
2. 生成前确定检查证据，写入前后比较缺线和多线，定位至视图与毫米坐标。发现差异先拦截并回到源几何重新推导，保留原始报告。只有独立证据充分时才可自动修正。保留用户线条和注记，禁止靠删检查、改基准或放宽阈值消除差异。
3. UNVERIFIED 表示缺少独立依据，不能宣称几何完整。MATCHED_SCOPE 仅限指定区域和受支持的线型。HOLD 禁止按完成图交付。ROUNDTRIP_OK 仅代表文件读写一致。逐条说明检查范围、保留项及未检查视图。

Obtain expected visible edges from the approved model, drawing or independent dimensions before drafting. Record revision, view direction, coordinate frame, units and checked area. Never derive the sole acceptance reference from the job entity list or the generated DXF. Evaluate material boundaries and visible edges behind a section separately. Check openings, end faces, slots and changes of section in the viewing direction. Never close gaps blindly.

Compare expected and observed edges in both directions before and after export. On mismatch, retain the evidence and locate each discrepancy by view and model coordinates. Rederive the geometry from source only where justified. Keep manual notes and geometry. Never remove checks, move the reference or change thresholds to obtain a pass. UNVERIFIED means no independent evidence. MATCHED_SCOPE covers only the identified geometry. HOLD blocks delivery as complete. ROUNDTRIP_OK is a file fidelity result only.

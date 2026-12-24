## 轮廓完整性 / Outline completeness

1. 先从批准的模型、原图或独立尺寸表确定应有的可见边，保存来源、视向、范围和单位。禁止把待验图元列表或输出 DXF 自身当作独立依据。剖面材料边界与切面后方可见轮廓必须分别检查。每个孔口、端面、槽口、台阶和转折处都要按观察方向判断，不能按闭合轮廓机械补线。
2. 生成前确定检查证据，写入前后比较缺线和多线，定位至视图与毫米坐标。发现差异先拦截并回到源几何重新推导，保留原始报告。只有独立证据充分时才可自动修正。保留用户线条和注记，禁止靠删检查、改基准或放宽阈值消除差异。
3. UNVERIFIED 表示缺少独立依据，不能宣称几何完整。MATCHED_SCOPE 仅限指定区域和受支持的线型。HOLD 禁止按完成图交付。ROUNDTRIP_OK 仅代表文件读写一致。逐条说明检查范围、保留项及未检查视图。

Obtain expected visible edges from the approved model, drawing or independent dimensions before drafting. Record revision, view direction, coordinate frame, units and checked area. Never derive the sole acceptance reference from the job entity list or the generated DXF. Evaluate material boundaries and visible edges behind a section separately. Check openings, end faces, slots and changes of section in the viewing direction. Never close gaps blindly.

Compare expected and observed edges in both directions before and after export. On mismatch, retain the evidence and locate each discrepancy by view and model coordinates. Rederive the geometry from source only where justified. Keep manual notes and geometry. Never remove checks, move the reference or change thresholds to obtain a pass. UNVERIFIED means no independent evidence. MATCHED_SCOPE covers only the identified geometry. HOLD blocks delivery as complete. ROUNDTRIP_OK is a file fidelity result only.

### 绘图入口 / Drawing commands

基础任务在 job 顶层提供非空 outline_checks 数组。每一项需有单独来源。使用高级依赖环境。线坐标以输出模型空间中的毫米表示，英寸图先换算一次。验收范围内所有可见边均应提供，不能只给一小段却把整个图圈入。下列示例仅展示字段，在真实任务中替换为独立记录。

For basic jobs, use a nonempty top-level outline_checks array in the advanced environment. Supply all visible paths in the specified window from an independent source. Use model millimetres in the output coordinate frame, including when the drawing stores inches. The following example illustrates the data format.

~~~json
{
  "outline_checks": [{
    "kind": "reference_paths",
    "source": "Approved detail R2 / view A",
    "window_mm": [0,0,50,30],
    "layers": ["outline"],
    "paths_mm": [[[5,5],[45,5],[45,25],[5,25],[5,5]]],
    "tolerance_mm": 0.01
  }]
}
~~~

窗口检查支持平面 LINE、LWPOLYLINE、CIRCLE、ARC、ELLIPSE、SPLINE。折线参考要达到声明的曲线离散精度。默认比较距离 0.01 mm，允许范围为大于 0 且不大于 0.05 mm，是软件匹配距离。法兰样例可用 kind=flanged_bush，按 [专项约定](advanced.md) 提供 centre_mm 和 dimensions_mm 两个数组。不要将该类型用于其他零件。报告中的 missing 和 extra 包含端点、范围及长度。超出视窗、遮挡意图、重复重叠线、不可见线、线型相位和断线小于阈值均需另核。

The 2D guard accepts planar LINE, LWPOLYLINE, CIRCLE, ARC, ELLIPSE and SPLINE geometry. Discretize source curves adequately. The comparison distance defaults to 0.01 mm and must be positive and at most 0.05 mm. These are software thresholds. For the flanged bush fixture only, use kind=flanged_bush and the centre_mm and dimensions_mm arrays in [the reference](manual.en.md). The missing and extra lists contain endpoints, bounding boxes and lengths. Areas outside the window, occlusion intent, coincident copies, hidden lines, linetype phase and sub-threshold gaps are outside this check.

STEP 模式重新读取源模型，另用前半空间切除后投影，再按有效剖切段裁剪。检查基础图和重开的读回图，逐页保存 geometry-base.json 和 geometry-reopened.json。图纸图元和报告均用模型毫米。两条求解路径共用 OCCT 内核和剖切方案，不能排除共同误差或错误设计意图。二维裁切仍为 UNVERIFIED。发现差异后，保留工作副本供诊断，不作为合格成品。

STEP jobs reopen the source model, remove the front half-space, project the remaining solid and clip its projection to each leg. Check geometry-base.json and geometry-reopened.json per page. All coordinates use model millimetres. Both paths share OCCT and a cutting plan, so common-mode errors and incorrect design intent remain possible. A 2D crop stays UNVERIFIED. Failed outputs are diagnostic copies only.

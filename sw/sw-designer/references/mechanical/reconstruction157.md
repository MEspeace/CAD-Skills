# 1.5.7 陌生 STEP 的特征重建和保存联动

1. 以 STEP 文件及其摘要为独立基准。识别有效单实体的极值支持平面，检查端面面积乘高度、方向和归一化坐标，按实际线段、圆弧及闭合内环建立拉伸候选。双向布尔差超限、形体不确定、轮廓断开或含不支持曲线时停止。不得把原始导入实体命名成可编辑特征。
2. 本机程序可建 Blank 拉伸、Slot 轮廓切除、Bores 等径孔组及命名位置尺寸。圆孔按直径归组只是一种候选设计关系，需确认是否有独立修改要求。复杂外形的原生线弧可编辑但可能欠约束。明确记录识别假设及未恢复的设计历史。对孔径、厚度、中心位置、体积、剖切和视图逐项验收。
3. 保存后通知只入队。等待模型稳定，读取实际版次与重建状态，确认是本次新副本，保留用户原件和已完成快照。只比较上一个有效状态，避免同值回退被全局去重。核对模型值、原生尺寸显示、STEP 实体差、DXF 视图和 PDF 印迹。校核过程中收到新的保存或源变动应停在待核，不让旧快照冒充最新结果。
4. 经测试的联动对象为已生成副本的厚度与第一组圆孔直径。自动试验是原始、增大、回退和重复保存。在线试验还在最新索引更新前检查形状。未实测长期真人交互、装配体、任意拓扑变化、后台服务或恢复所有原始特征。不得把示例值作为生产依据。

## Design recovery and save-event discipline

Rebuild only a proven straight extrusion with closed line and circular-arc wires. Preserve source hashes and the coordinate transform. Mark equal-diameter grouping and underdefined sketches explicitly. Test reconstructability by a two-sided solid comparison. Queue save notifications without changing the drawing inside the callback. Recheck native linked dimensions, drawing references, exported geometry and print output. Keep the previous verified revision when acceptance fails.

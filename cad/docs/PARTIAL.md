# 1.4.6 本地验证 / Local evaluation

[证据规则与运行命令 / Evidence and commands](../cad-draw-2d/references/partial.md) · [规划 / Planning](../cad-plan-2d/references/partial.md)

| 旧样本回归 / Regression case | 一张受损图与模型 / Single | 另加同版受损副本 / With peer |
|---|---:|---:|
| 1.4.5 英国建筑楼层歧义 / Ambiguous floors | 52 / 57 | 57 / 57 |
| 1.4.4 七种机械与七种建筑配置 / 14 profiles | 3,122 / 4,568 | 4,568 / 4,568 |
| 已执行但与故障不符的改动 / Unmatched edits | 0 | 0 |

两列在相同故障上分别评分，不能累加。英国建筑单图只修两种切高共有的 49 处缺失和 3 处多余线条，保留 3 个柱轮廓与 2 个局部项。副本中独有的柱轮廓支持 1,200 mm，排除 3,968.6 mm。其余 14 张可恢复 28 张主体视图，仍缺 1,446 个详图项。副本中幸存的曲线可约束详图的位置、方向、比例和裁切。英国机械样本用一条 47 点连续曲线核对镜像。去掉上述两项关键证据分别复跑，互证路径均停止写入。

这是针对曾经失败样本调试后的受控回归。副本为同一测试图的另一种损坏版本。原始模型、方向与图层约定均受约束。每组在同专业模型中计算候选，恢复阶段不读完整对照或故障表。使用 AutoCAD 2024 生成、打印、重开 30 张恢复 DWG，按操作、视图、图元数量、长度和路径逐一核对，机械阈值 0.01 mm，建筑 0.05 mm。复核尺寸与指定保护字段。150 次额外反例均停改。结果不涵盖任意来图、所有楼层、生产公差或全部 DWG 属性。证据不足时不保证恢复。未发布。

## English

The two columns score the same faults under different evidence conditions. For the ambiguous IFC case, 49 additions and three removals agree across both levels. Three column outlines and two detail edits remain disputed until a distinctive surviving column supports 1,200 mm. The 14 earlier sheets have 28 recoverable full views and 1,446 detail edits that require additional evidence. The UK mechanical case uses a surviving continuous 47-vertex polyline to test a mirrored alternative. Removing either critical witness in separate trials stopped the paired run.

These were previously failed, known fixtures used in development. Each peer is a different damaged version of the same test drawing. Geometry is derived from approved models. Recovery had no access to grading keys or intact controls in the test directories. Thirty recovered DWGs were plotted and reopened in AutoCAD 2024. Edits were matched one-to-one against the injected faults with 0.01 mm mechanical and 0.05 mm architectural thresholds. Native dimension readings and selected protected properties were checked. All 150 additional negative trials held. These are scoped regression results, with no certification for general drawings or production use.

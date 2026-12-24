# 多解与重损图的核对 / Planning a partial review

1. 固定受损原件、单位、批准模型及版次，区分生成图层、人工图层与有效的尺寸。收集同图同版的另一份受损图时，先核实来源与设计状态。分别登记模型和副本的 SHA-256。摘要用于核对文件身份，审批依据另存。
2. 对[有剖切符号和闭合尺寸链的图](intent.md)，列出所有有证据支持的切高。外廓相同的楼层按整条路径、视图和改动对象比较，只建议共同改动。若无法排除其他模型、关联视图或候选重建失败，暂停。
3. 对两张有旋转的实尺主体视图和一个空圆框，记录两宽一高原生尺寸的界点。借助残线与模型核对方向、镜像和重合。空圆框本身无法确定源点、角度与比例，保留待核。
4. 如有可信同版副本，标出能排除其他切高的独有构件，或残留详图与模型的对应关系。审核后交给 cad-draw-2d 的 partial_recovery.py。分别列明确定项、保留项和依据。推断依据限于原件、获准模型和获准的同版副本。

## English

Record the original, approved revisions, units, exclusive generated layer and native dimensions. Keep approvals separate from hashes. For [an indexed plan](intent.md), enumerate plausible levels of the same model and compare whole edits. Stop if another model or companion view competes. For two full views at true scale, use the three overall dimension witnesses and remaining geometry. An empty circle alone leaves detail placement unresolved. Accept an independently approved damaged copy of the same sheet only when it supplies a discriminating object or model-supported detail pose. Hand the evidence to cad-draw-2d and list all changes and unresolved items separately. Never use grading data or the intact control as evidence.

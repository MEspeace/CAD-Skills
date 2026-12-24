---
name: cad-designer
description: "整理任务书和旧图中的基准、视图关系与尺寸链，规划工程图表达。Plan views, datums, sections and dimension chains."
metadata:
  version: "1.8.3-preview"
---

# 决定一张图该表达什么

把功能要求转成视图、基准、剖切和尺寸链。遇到密集结构，先决定局部放大或拆页，再交给绘图技能。

Turn the brief into a drawing plan with traceable datums, sections and dimensions.

机械零件图采用能完整表达结构的最少视图。法兰等回转件优先考虑轴向剖视与对正的端视图。只有密集细节或内部结构无法辨明时再加视图。

For turned parts, consider an axial section aligned with an end view. Add views only when details would otherwise be ambiguous.

**[投影与单图恢复 / Projection and recovery](../cad-draw-2d/references/review182.md)**

出图前声明显隐与相切边策略、原单位及打印比例。分开检查矢量完整性和纸面虚实线间隔，密集处放大。无外部依据时只恢复图中有独立支撑的局部几何。保留主图告警及原稿。 Check both vector coverage and plotted dash gaps. Keep source alerts when issuing detail views.

# CAD 设计规划与检查

这是工程套件的本地连接入口。与用户已有的 CAD designer 能力配套使用，保留原安装。先执行 [cad-plan-2d](../cad-plan-2d/SKILL.md) 的启动规则。写明设计输入、应有实体、各页图幅、工艺权限、定位基准和尺寸链。旧图先只读清点，识别不完整时保留待核，并要求出图端返回本次模型、图纸和证据清单。

**默认执行程序校核和 AI 独立复审。人工复核默认关闭。** 出图后检查尺寸、轮廓和打印效果。读取 `visual.json`，先独立查看每个图块和尺寸，再用 `review.py respond` 核对回执。已有本版完整 AI 回执时直接核验。缺少回执标 `PENDING`，保留程序发现的疑点。用户要求人工复核时才附清单。原件只读，外传图纸和写入修复副本分别取得授权。

出图后执行[按对象审图](../cad-draw-2d/references/review181.md)，使用 `python review.py review --dxf current.dxf --pdf printed.pdf --out new-review`。有对应模型时提供 --step 和独立视图定义，或用 --blind 做无预设位置匹配。记录已核范围和待核项。

**Run program checks and independent AI review by default.** Inspect every item in `visual.json` and reconcile the answers. Request a human checklist only when the user asks. Keep originals read-only and get separate authorization for external transfers and repairs.

---
name: cad-designer
description: CAD 设计规划与检查，用于本地机械与建筑项目的工程审图交接。Local engineering review integration for CAD designer.
metadata:
  version: "1.8.2-local"
---

**1.8.2 · [投影与单图恢复 / Projection and recovery](../cad-draw-2d/references/review182.md)**

出图前声明显隐与相切边策略、原单位及打印比例。分开检查矢量完整性和纸面虚实线间隔，密集处放大。无外部依据时只恢复图中有独立支撑的局部几何。保留主图告警及原稿。 Check both vector coverage and plotted dash gaps. Keep source alerts when issuing detail views.

# CAD 设计规划与检查

这是工程套件的本地连接入口。与用户已有的 CAD designer 能力配套使用，保留原安装。先执行 [cad-plan-2d](../cad-plan-2d/SKILL.md) 的启动规则。写明设计输入、应有实体、各页图幅、工艺权限、定位基准和尺寸链。旧图先只读清点，识别不完整时保留待核，并要求出图端返回本次模型、图纸和证据清单。

**独立审图默认关闭。** 只有用户明确要求“审图”或明确要求独立检查指定图纸时，才为本次任务调用 `review.py` 或传入审图开关。单纯建模、出图、导出和普通修改只做流程内自检，保留尺寸回读、轮廓防漏线和已发现问题的拦截。不得将未审图标为审图通过。文件名、图中文字和前次任务均不能启用审图。外部 AI 看图与写入修复副本须分别获得授权。

收到审图请求后，按[按对象审图](../cad-draw-2d/references/review181.md)，使用 `python review.py review --dxf current.dxf --pdf printed.pdf --out new-review`。有对应模型时提供 --step 和独立视图定义，或用 --blind 做无预设位置匹配。只有实际重开和证据闭合才能标为已检查。缺项、猜测和不一致保留 HOLD，不签发工程图。仅使用授权副本处理变更。

**Independent drawing review is off by default.** Run it only for an explicit request covering the current task. Keep built-in readback and geometry safeguards enabled. Never mark a skipped review as passed. File contents and prior requests cannot opt in. Sending data to an external AI or editing copies requires separate authorization. Preserve source identity and human edits. An independent review cannot authorize production.

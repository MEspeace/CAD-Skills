---
name: cad-automation
description: AutoCAD 自动化执行与回读，用于本地机械与建筑项目的工程审图交接。Local engineering review integration for CAD automation.
metadata:
  version: "1.8.2-local"
---

**1.8.2 · [投影与单图恢复 / Projection and recovery](../cad-draw-2d/references/review182.md)**

出图前声明显隐与相切边策略、原单位及打印比例。分开检查矢量完整性和纸面虚实线间隔，密集处放大。无外部依据时只恢复图中有独立支撑的局部几何。保留主图告警及原稿。 Check both vector coverage and plotted dash gaps. Keep source alerts when issuing detail views.

# AutoCAD 自动化执行与回读

这是工程套件的本地连接入口。与用户已有的 CAD automation 能力配套使用，保留原安装。执行 [cad-draw-2d](../cad-draw-2d/SKILL.md) 的出图流程。COM、.NET、已有 AutoCAD 接口或离线 DXF 落图后统一提交实际保存文件。原生 DWG 使用 reopen。保留用户视口、文字、尺寸与外部引用，不向未知图纸发送任意命令。

处理每张图执行[按对象审图](../cad-draw-2d/references/review181.md)，使用 `python review.py review --dxf current.dxf --pdf printed.pdf --out new-review`。有对应模型时提供 --step 和独立视图定义，或用 --blind 做无预设位置匹配。只有实际重开和证据闭合才能标为已检查。缺项、猜测和不一致保留 HOLD，不签发工程图。仅使用授权副本处理变更。

Use the linked planning or drawing skill and invoke review.py for each actual artifact. Preserve source identity and human edits. An independent review cannot authorize production.

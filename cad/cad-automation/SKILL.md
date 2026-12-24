---
name: cad-automation
description: "调用本机 AutoCAD 生成、重开、打印及修复 DWG 副本。Use AutoCAD to create, reopen, plot or repair a DWG copy."
metadata:
  version: "1.8.3-preview"
---

# 用 AutoCAD 核对真实文件

将绘图结果写入新文件，重开读取原生图元、尺寸和图框。需要修改时先生成预案，通过复验后再交付副本。

Create a separate drawing, read back native objects and verify changes against the source.

按目标尺寸打印，核对 PDF 纸张、字体、中文与直径符号。逐孔检查剖切材料和保留侧可见边。核对交付文件夹中实际图纸的数量和类型。

Check printed sheet size, fonts, diameter symbols and visible rear edges through the cut. Verify the delivered sheet count and type.

**[投影与单图恢复 / Projection and recovery](../cad-draw-2d/references/review182.md)**

出图前声明显隐与相切边策略、原单位及打印比例。分开检查矢量完整性和纸面虚实线间隔，密集处放大。无外部依据时只恢复图中有独立支撑的局部几何。保留主图告警及原稿。 Check both vector coverage and plotted dash gaps. Keep source alerts when issuing detail views.

# AutoCAD 自动化执行与回读

这是工程套件的本地连接入口。与用户已有的 CAD automation 能力配套使用，保留原安装。执行 [cad-draw-2d](../cad-draw-2d/SKILL.md) 的出图流程。COM、.NET、已有 AutoCAD 接口或离线 DXF 落图后统一提交实际保存文件。原生 DWG 用 `reopen` 重开并回读。保留用户视口、文字、尺寸与外部引用，不向未知图纸发送任意命令。

**默认执行程序校核和 AI 独立复审。人工复核默认关闭。** 出图后检查尺寸、轮廓和打印效果。读取 `visual.json`，先独立查看每个图块和尺寸，再用 `review.py respond` 核对回执。已有本版完整 AI 回执时直接核验。缺少回执标 `PENDING`，保留程序发现的疑点。用户要求人工复核时才附清单。原件只读，外传图纸和写入修复副本分别取得授权。

出图后执行[按对象审图](../cad-draw-2d/references/review181.md)，使用 `python review.py review --dxf current.dxf --pdf printed.pdf --out new-review`。有对应模型时提供 --step 和独立视图定义，或用 --blind 做无预设位置匹配。记录已核范围和待核项。

**Run program checks and independent AI review by default.** Inspect every item in `visual.json` and reconcile the answers. Request a human checklist only when the user asks. Keep originals read-only and get separate authorization for external transfers and repairs.

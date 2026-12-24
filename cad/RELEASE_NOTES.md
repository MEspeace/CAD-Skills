# CAD Skills 1.8.3 Preview

双击根目录的 `Install.cmd`，将四个 CAD 技能、两个 SolidWorks 技能与工程 Token 引擎安装到同一环境。支持单客户端、项目安装、离线依赖及回滚。旧版两技能安装方法见[便携版说明](docs/SETUP.md)。

Run `Install.cmd` at the repository root for all six skills and the shared engineering review engine. Select one client or both, prepare an offline kit and roll back the latest update.

# CAD Skills 1.8.2-local

[投影、纸面与单图恢复 / Projection, print and recovery](cad-draw-2d/references/review182.md)

机械图新增原生视图见证、连续虚线校核、密集区域放大及工作副本恢复。模型、任务要求和图纸分别核对。默认执行程序校核和 AI 复审，人工复核按需开启。

This update adds native view evidence, plotted dash checks, crowded-path details and guarded restoration on private copies.


## 复核流程 / Review workflow

[程序校核和 AI 独立复审](cad-draw-2d/references/review181.md)随出图执行。需要人工清单时使用 `--human-review`。原生图纸会重开核对尺寸、线型和实际打印效果。

Automated checks and AI review run with drawing generation. Add `--human-review` for a human checklist. The native workflow reopens the drawing to check dimensions, line types and plotted output.

[历史版本 / Earlier releases](CHANGELOG.md)

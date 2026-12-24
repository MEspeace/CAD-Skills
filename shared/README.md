# 工程 Token 与审图引擎 / Engineering Tokens

六个技能共用 [engtokens](engtokens) 记录几何、尺寸、单位、来源文件和实例身份。审图引擎根据实际文件建立任务，按修订号把程序判断与 AI 观察关联起来。安装器将此目录和绘图脚本放在同一版本目录中。

| 输出 | 用途 |
|---|---|
| `evidence.et.json` | 记录模型、视图、尺寸和图元证据 |
| `report.json` | 查看程序检出的差异、缺少的输入和已覆盖的检查范围 |
| `visual.json` | 把图块与尺寸分配给当前 AI 助手 |
| `decision.json` | 保存核验后的 AI 回执与合并结果，文件名由调用方指定 |
| `human-review.md` | 仅在要求人工复核时附加清单 |

原始单位与换算值同时保留。缺少图面输入时，先看哪些任务能执行。`PENDING` 表示等候 AI 回执，`HOLD` 表示证据缺失或有未解决的差异。

All six skills share the same revision-bound evidence. A Token here is an engineering record linking an object or measurement to its source. Program results and AI observations stay separate until coverage and revision checks succeed. The assistant reviews available evidence by default. External data transfers require authorization.

[审图命令 / Commands](../cad/cad-draw-2d/references/review181.md) · [数据格式 / Template](engtokens/template.json) · [历史验证 / Earlier tests](../reports/et-0.1.md)

# CAD Skills · 1.8.2 Preview

**从三维模型出图，再用独立证据校核投影、尺寸和打印效果。**

[English](#english) · [项目贡献](#contributors) · [绘图与校核流程](cad/cad-draw-2d/references/review182.md) · [本轮实测](reports/1.8.2.md) · [SolidWorks 特征树与配合](reports/tree-1.8.2.md)

CAD Skills 为 AutoCAD 和 SolidWorks 提供六个技能入口。输入设计要求、已有模型或图纸，AI 可按任务选择建模、投影、出图和校核工具。

## 从一句需求开始

**程序校核和 AI 复审默认开启。人工复核按需开启。**

| 你说 | 助手执行 |
|---|---|
| 帮我画一张 A3 零件图 | 先建模再出图，回读尺寸和轮廓，由 AI 独立核对图面 |
| 帮我审图 | 对照现有图纸和可用设计依据，列出差异和位置 |
| 画完后给我人工复核 | 完成自动检查，另外生成一份人工复核清单 |

AI 助手默认接收图块和尺寸任务。单独运行脚本时，`PENDING` 表示等待 AI 回执。将图纸发给外部服务或写入修复副本前，分别确认授权。[查看流程和命令](cad/cad-draw-2d/references/review181.md)

## 为什么还要看打印图

这根凸轮轴的隐藏圆弧在 DWG 里使用虚线图层。由于曲线被切成很多短段，每段都从实线起笔，打印时弧线看起来连成了一整条。现在生成端延续虚线间隔，检查端从打印页复核实际空隙。

| 首轮打印 · Before | 重新出图 · After |
|---|---|
| ![短段重新起笔导致隐藏圆弧看起来连续](docs/cam-before.png) | ![重新打印后可见圆弧虚线间隔](docs/cam-after.png) |

## 实测范围

| 试验 | 本轮结果 | 仍需复核 |
|---|---|---|
| 七套机械配置与五个外来模型 | 36 张原生 DWG，24 处注入错误全部检出，9/12 张错图修复通过 | 3 张外来图有 10 条隐线难以辨认，已输出独立放大图并保留主图告警 |
| 历史投影差异 | 551 项中 514 项有等价或显示依据，37 项为圆弧近似超限 | 修正只用于独立导出副本 |
| 只提供残缺 DWG | 12 份损坏图中恢复 10 份，9 份未改图均未补线 | 12 份损坏图取自 4 张原图，恢复结果集中在 2 张 |
| SolidWorks | 53 张草图完全约束，两个装配恢复 20 个配合 | 部分销套仍可绕轴转动，重开需要检查重建警告 |

中国、ISO、欧洲、德国、英国、美国和日本七个机械配置各验证一种结构。实测页标注外廓尺寸，完整加工尺寸与地区标准符合性另行核对。`HOLD` 表示存在差异或缺少依据，`REVIEW` 表示所列检查未发现待核项。

## 开始使用

保留完整目录，特别是 `shared/` 和 `cad/cad-draw-2d/scripts/`。在 Windows 上使用 Python 3.11 或兼容版本。PDF 核对需要 Poppler 的 `pdfinfo`、`pdftotext` 和 `pdftoppm`。原生 DWG 与 SolidWorks 功能分别依赖本机软件和相应的 API，本轮验证环境为 AutoCAD 2024、SolidWorks 2025。

```powershell
git clone https://github.com/MEspeace/CAD-Skills.git
Set-Location CAD-Skills
python -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r cad/requirements-advanced.txt
& $python cad/tools/check_package.py
& $python cad/cad-draw-2d/review.py --help
& $python tests/test_engine182.py
```

用自带样例出图，第二次额外生成供人查看的清单。两次都执行同样的程序校核，并为 AI 生成逐项复审任务。

```powershell
$draw = "cad/cad-draw-2d/scripts/cad.py"
$job = "cad/cad-draw-2d/assets/part.json"
& $python $draw $job --out demo-draft
& $python $draw $job --out demo-human --human-review
```

打开 `demo-draft/drawing.dxf` 查看图纸，`review181/visual.json` 包含 AI 任务。第二次输出还包含 `demo-human/review181/human-review.md`。该样例只提供二维几何，文件可以回读，缺少三维和打印依据的检查项仍为 `HOLD`。

| 入口 | 用途 |
|---|---|
| [cad-plan-2d](cad/cad-plan-2d/SKILL.md) · [cad-designer](cad/cad-designer/SKILL.md) | 需求、标准、图纸配置和表达方案 |
| [cad-draw-2d](cad/cad-draw-2d/SKILL.md) · [cad-automation](cad/cad-automation/SKILL.md) | 投影、原生出图、重开、纸面核对与副本修复 |
| [sw-designer](sw/sw-designer/SKILL.md) · [solidworks-automation](sw/solidworks-automation/SKILL.md) | 参数化建模、特征树、装配配合和原生工程图 |
| [审图命令](cad/cad-draw-2d/references/review181.md) · [1.8.2 增量说明](cad/cad-draw-2d/references/review182.md) | 动态检查清单、证据绑定、预览和回滚 |

本仓库保留内部标识 `1.8.2-local`。原生集成测试需要自备 CAD 软件、字体和模型，公开仓库提供源码、测试脚本及自制示例。

## English

CAD Skills builds and checks mechanical drawings with AutoCAD and SolidWorks. **Program checks and independent AI review are on by default. Human review is optional.** Ask for a human review or pass `--human-review` to add a checklist. The SolidWorks tree command uses `-HumanReview`.

The calling AI checks the tasks in `visual.json`. A standalone script records `PENDING` until an AI returns its observations. Use the [review guide](cad/cad-draw-2d/references/review181.md) to connect an authorized reviewer. External transfers and edits to copies require separate permissions.

The 1.8.2 preview covers seven mechanical profiles and five additional models. The test set contained 36 native DWG sheets. The checker detected 24 injected changes. Nine of twelve edited copies passed the full repair check. Three remained on hold because ten hidden paths were difficult to read at the printed scale. Enlarged diagnostic views preserve these findings. Separate single-sheet trials recovered 10 of 12 damaged cases. These are development measurements on a limited sample.

See the [bilingual workflow](cad/cad-draw-2d/references/review182.md), [SolidWorks instructions](sw/solidworks-automation/scripts/tree190/refine182/README.md) and [projection evidence](reports/equivalence-1.8.2.md). The local test environment used AutoCAD 2024 and SolidWorks 2025. The public repository includes source code, tests and original examples.

<a id="contributors"></a>
## 项目贡献 · Contributors

**[MEspeace](https://github.com/MEspeace)** 负责项目方向、工程需求和使用反馈。以下 AI 工具参与了开发与验证。

| AI 协作者 | 主要贡献 |
|---|---|
| **Claude** · Anthropic | 算法讨论、工程图视觉复核、异常定位与反例设计 |
| **Codex** · OpenAI | 绘图和建模工具开发、审图引擎集成、原生测试与版本维护 |

Claude contributed to algorithm reviews, visual inspection and fault-case design. Codex contributed to implementation, integration, native testing and release preparation. See the [contribution guide](cad/CONTRIBUTING.md).

## 来源与许可 · Attribution

基于 [Delancy / cad-skills](https://github.com/delancy827/cad-skills) 的工作继续开发。保留 [CAD 来源和许可范围](cad/ATTRIBUTION.md)、[CAD 许可](cad/LICENSE)、[SolidWorks 自动化许可](sw/solidworks-automation/LICENSE) 与 [设计技能许可](sw/sw-designer/LICENSE)。标准编号与独立编写的规则卡仅作项目配置参考。第三方资料适用各自的许可条款。

This project builds on Delancy's work. The linked component notices and upstream MIT licenses are retained. Third-party standards, products and sample sources remain subject to their respective terms.

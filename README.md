# CAD Skills · 1.8.2 Preview

**从三维模型出图，再用独立证据校核投影、尺寸和打印效果。**

[English](#english) · [绘图与校核流程](cad/cad-draw-2d/references/review182.md) · [本轮实测](reports/1.8.2.md) · [SolidWorks 特征树与配合](reports/tree-1.8.2.md)

这是一套面向 AutoCAD 和 SolidWorks 的工程技能与本地工具。机械制图先核对任务书和单位，再建立或读取三维实体，按项目要求配置图框、投影和线型。出图后回读 DWG、DXF 与打印页，分别核查原始要求、模型和实际图纸。只有残图时，工具可以根据图内证据提出有限的补线方案。证据不足时保留原件并列出疑点。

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
| 只提供残缺 DWG | 12 份损坏图中恢复 10 份，9 份未改图均未补线 | 样本来自少量原图，尚不能推断通用成功率 |
| SolidWorks | 53 张草图完全约束，两个装配恢复 20 个配合 | 部分销套仍可绕轴转动，重开需要检查重建警告 |

本次机械配置包括中国、ISO、欧洲、德国、英国、美国和日本。每个配置各验证一个不同结构。测试页包含外廓尺寸，不代表完整的生产图或地区标准认证。`HOLD` 表示有疑点或缺少依据，`REVIEW` 仅覆盖所列检查范围。所有结果均须工程审核。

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

| 入口 | 用途 |
|---|---|
| [cad-plan-2d](cad/cad-plan-2d/SKILL.md) · [cad-designer](cad/cad-designer/SKILL.md) | 需求、标准、图纸配置和表达方案 |
| [cad-draw-2d](cad/cad-draw-2d/SKILL.md) · [cad-automation](cad/cad-automation/SKILL.md) | 投影、原生出图、重开、纸面核对与副本修复 |
| [sw-designer](sw/sw-designer/SKILL.md) · [solidworks-automation](sw/solidworks-automation/SKILL.md) | 参数化建模、特征树、装配配合和原生工程图 |
| [审图命令](cad/cad-draw-2d/references/review181.md) · [1.8.2 增量说明](cad/cad-draw-2d/references/review182.md) | 动态检查清单、证据绑定、预览和回滚 |

本项目从本地验证版本 `85c9f8f` 整理而来，保留内部标识 `1.8.2-local`。历史报告中提到的本机运行目录、原始 CAD 文件、标准原文、商业字体和会话日志不随仓库提供。部分集成测试需要自备数据和原生软件。外部 AI 观察须在获得图纸传输授权后启用。

## English

CAD Skills is a model-first drafting and review toolkit for AutoCAD and SolidWorks. It checks the brief, the model and the plotted sheet separately. The repository contains six skill entry points, the local review engine, shared engineering token adapters, source code and validation notes. Keep the directory layout intact and use the PowerShell setup above.

The 1.8.2 preview covers seven mechanical profiles and five additional models. The test set contained 36 native DWG sheets. The checker detected 24 injected changes. Nine of twelve edited copies passed the full repair check. Three remained on hold because ten hidden paths were difficult to read at the printed scale. Enlarged diagnostic views preserve these findings. Separate single-sheet trials recovered 10 of 12 damaged cases. These are development measurements on a limited sample.

See the [bilingual workflow](cad/cad-draw-2d/references/review182.md), [SolidWorks instructions](sw/solidworks-automation/scripts/tree190/refine182/README.md) and [projection evidence](reports/equivalence-1.8.2.md). The local test environment used AutoCAD 2024 and SolidWorks 2025. Raw CAD files, proprietary standards, fonts, binaries and private session logs are excluded. Use authorized copies for repair and obtain permission before sending any drawing to an external AI provider. No result grants manufacturing approval.

## 来源与许可 · Attribution

基于 [Delancy / cad-skills](https://github.com/delancy827/cad-skills) 的工作继续开发。保留 [CAD 来源和许可范围](cad/ATTRIBUTION.md)、[CAD 许可](cad/LICENSE)、[SolidWorks 自动化许可](sw/solidworks-automation/LICENSE) 与 [设计技能许可](sw/sw-designer/LICENSE)。标准编号与独立编写的规则卡仅作项目配置参考。第三方资料适用各自的许可条款。

This project builds on Delancy's work. The linked component notices and upstream MIT licenses are retained. Third-party standards, products and sample sources remain subject to their respective terms.

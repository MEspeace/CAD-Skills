# 1.7.1-local · 机械任务先配置 / Setup before geometry

[1.7.1-local · 机械任务启动规则 / Mechanical startup](../cad-draw-2d/references/startup171.md) · [预设 / Preset](../cad-draw-2d/references/startup171.json) · [图纸目录 / Sheet register](../cad-draw-2d/references/project171.json)

接到任务后先配置图纸要求、图层线型线宽、字体和字高、标题栏、标注顺序、尺寸链与装配明细，再建模出图。本轮七种机械配置用双销定位件各实画一张 A3 零件图和一张 A1 总装图。

Freeze sheet, font, line, title, dimension and parts-list settings before modeling. The seven mechanical profiles were tested on an A3 part and a matching A1 assembly of the same fixture family per profile. Review only.

# 1.7.0-local · 机械先建模再出图 / Model-first mechanical review

[1.7.0-local · 机械先建模再投影 / Model first](../cad-draw-2d/references/triangle170.md) · [原文校核 / Original brief](../cad-draw-2d/references/intent170.md) · [图模校核 / Projection audit](../cad-draw-2d/references/projection170.md)

七个机械配置使用同一入口。受控板件可执行三方校核，只有 STEP 的复杂件仅报告几何范围。

Local evaluation only. Supported plate briefs have three evidence checks. Imported STEP samples receive geometry-only review. No production approval or release.

# 1.6.3 机械复核 / Mechanical validation

[几何与选视](../cad-draw-2d/references/inclined163.md) · [清点与状态](../cad-draw-2d/references/coverage163.md) · [腰槽与凸台](../cad-draw-2d/references/shape163.md)

AutoCAD 2024 本机验证，七机械配置。125 张正常复核图含补读及局部附页。另有 24 张故障 DWG 和按回读数据制作的反例。陌生样本 14 套从已通过预检的候选选择。三件旧图复验 HOLD。未验证建筑、SolidWorks、实物或工艺。

Local testing covered seven mechanical profiles. The 125 review sheets include enlargements and focused studies. The combined checks rejected all 24 damaged native DWGs. The 14 unfamiliar master sets came from a preflighted subset. Three legacy cases remain on hold. Results cover the listed models and checks.

# 1.6.2 本机复核 / Local verification

[孔位与视图](../cad-draw-2d/references/bore162.md) · [跨页归属](../cad-draw-2d/references/ownership162.md) · [工序尺寸](../cad-draw-2d/references/process162.md)

七机械配置。27 张孔位图和 14 张工序图在 AutoCAD 2024 实画、重开和复核。孔位图新增 90 个定位尺寸，14 个受控故障 DWG 均拦截。工艺卡数据为仿真。未复测建筑、SolidWorks 或现场设备。

These results cover seven mechanical profiles. The test set contains 27 location sheets and 14 operation sheets, with 14 negative DWG controls rejected. Eight source parts were reused and two orthogonal bore blocks are new synthetic fixtures. Production readiness and general detection rates cannot be inferred.

# 1.6.1 本地试验 / Local verification

[操作和限制 / Procedure](../cad-draw-2d/references/expression161.md)

七个机械配置。主图册 37 页经 AutoCAD 2024 保存重开，另有文字板件和技术要求各 7 页。合计 24 张原生故障副本全被拦截。样本含 14 件以往验证件、1 件本轮新出图的板件、仿真设计和指定平面。仅限所测范围，未重新测试建筑。下文为历史记录。

The 37-page reading set and two seven-page studies were reopened in AutoCAD 2024. All 24 deliberately damaged DWGs were rejected. Designs and tolerance cases include synthetic inputs. Results do not imply general error rates, approval or architectural retesting. Older records follow.

# 1.4.1 Beta · 实测记录 / Verification

[简体中文](../README.md) · [English](../README_EN.md) · [生成步骤 / Setup](SETUP.md)

[新增地区卡和 28 张双语评审图 / Regional cards and 28 review sheets](REGIONS.md)

**范围 / Scope**　Windows x64，Python 3.12.16，AutoCAD 2024 Core Console，A3 横向评审图。另用 Python 3.10.11 跑通基础 DXF、SVG。中文和空格同时用于源文件目录、临时目录、虚拟环境及输出目录。实测对象均为本仓库可重建的样例。

Windows x64, Python 3.12.16 and AutoCAD 2024 Core Console were used for the native A3 review sheets. The basic DXF and SVG workflow was also exercised on Python 3.10.11. Input, temporary, virtual environment and output paths included Chinese characters and spaces. The fixtures are generated from this repository.

## 正常样图 / Control drawings

| 样例 / Fixture | 检查 / Checks | 结果 / Result |
|---|---|---|
| [阶梯剖 / Offset](images/offset.png) | 150.25 × 90 mm, 2 native dimensions, 2 feature control frames | REVIEW · 0 reported differences |
| [旋转剖 / Aligned](images/aligned.png) | Same housing, second cutting path, dimensions and controls | REVIEW · 0 reported differences |
| [装配首页 / Assembly](images/assembly.png) | Items 1–19, separate CONFIG column | REVIEW · 0 reported differences |
| [装配续页 / Continuation](images/continuation.png) | Items 20–23, inherited parent level and repeated header | REVIEW · 0 reported differences |
| [法兰 / Flange](../cad-draw-2d/assets/cn-flange.json) | Basic DXF → DWG → DXF and independent DWG verification | ROUNDTRIP_OK |

前四页为原生高级路径，另有一张基础法兰图。新试件采用明确给定的剖切路径及测试公差，未评估推断设计意图的正确率。未绑定的零件序号仍列为待核。实测尺寸按图元 ID 对应到重开的实际句柄。两轮数据检查分别使用原始输入和生成前计划。

The four advanced sheets use supplied routes and synthetic tolerances. The fifth drawing exercises the basic path. Unlinked balloons remain under review. These tests evaluate file fidelity, placement and specified rules. They do not rate the correctness of inferred design intent.

## 六份独立改错图 / Six independent negative drawings

从合成试件重新生成六份故意改错的 DWG，逐份重开并对照未改动基线。所有用例均进入 HOLD，并命中预期错误码。Six new DWGs were produced with deliberate discrepancies, reopened and checked against unchanged baselines. Each reached HOLD with the expected diagnostics.

| 改动 / Mutation | 预期告警 / Expected diagnostic |
|---|---|
| [仅改显示 / Stale display](images/stale.png) · 150.25 → 999.99 | DIM_TEXT:size0 |
| 互换 150.25 与 90 的显示 / Swap labels | DIM_TEXT:size0, DIM_TEXT:size1 |
| 尺寸倍率 ×2 / Double DIMLFAC | DISPLAY_STYLE:size0 |
| [第 3、7 项互换配置 / Swap configurations](images/config.png) | BOM_SOURCE:3:configuration, BOM_SOURCE:7:configuration |
| 第 3、6 项互换数量 / Swap quantities | BOM_SOURCE:3:qty, BOM_SOURCE:6:qty |
| 改错续页第 20 项配置 / Wrong configuration on page two | BOM_SOURCE:20:configuration |

![仅改显示值的故意错误图 / Intentionally stale dimension](images/stale.png)

仅改显示的试件重开时测量值仍为 150.25，显示为 999.99。程序同时检查了原生标注文字与回读 DXF 中的尺寸块。试验结果仅对应以上样例，不能推断未知图纸的整体漏检率和误报率。

The stale specimen reopened with a measured value of 150.25 and a visible value of 999.99. Both native text and the dimension block in the returned DXF were checked. These controlled cases do not establish general false-positive or false-negative rates.

## 复跑 / Repeat

按 [安装说明](SETUP.md) 完成原生输出后执行下列命令。Use a new directory after completing the native runs in [Setup](SETUP.md).

~~~powershell
& $python tests/native_regression.py artifacts/offset artifacts/assembly --out artifacts/negative
& $python cad-draw-2d/scripts/cad.py cad-draw-2d/assets/cn-flange.json --out artifacts/flange --dwg
& $python cad-draw-2d/scripts/cad.py cad-draw-2d/assets/cn-flange.json --verify artifacts/flange/drawing.dwg
~~~

[离线测试清单 / Portable checks](../CONTRIBUTING.md) 当时包含 27 项基础规则、8 项高级几何、16 项补丁回归及 12 项[地区双语回归](REGIONS.md)，另有端到端冒烟测试。这些测试不需要 AutoCAD。仓库目前没有配置自动 CI，完整测试请按贡献指南在本机运行。The 63 tests in this release and the command-line smoke test run without AutoCAD. The repository has no CI workflow. Run the full suite locally as described in the contributing guide.

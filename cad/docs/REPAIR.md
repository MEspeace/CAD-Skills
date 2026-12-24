# 1.4.2 本地核查 / Local verification

[脚本和约束 / Commands and limits](../cad-draw-2d/references/repair.md)

AutoCAD 2024，A3，七个体系各一份机械、一份建筑。每种配置使用一个不同的外部模型。模型的产地不决定输出配置。每张有两幅视图和三项原生线性尺寸。机械图含投影、六次全剖和一次旋转剖。建筑图为水平及竖向切面。14 张图各做无错、改错、修复三份 DWG，分别重开打印。

| 体系 / Profile | STEP | IFC |
|---|---|---|
| CN | Schenkel | Bastide Montfuron |
| ISO | Extruder body | C20 Institute |
| EN | Motor mounting plate | Bloc P4 |
| DE | Y-axis motor holder | FZK Haus |
| UK | PSU cover | House Z |
| US | Extruder cover | Dental clinic |
| JP | Extruder idler | Office A |

每份改错图随机选取可区分的直线，删两条、断一条、加三条，另把一条正确线拆成两段。修复进程仅接收受损 DWG 的读回 DXF、模型和登记数据。修复后由独立判分程序按操作、图层、双端点一一核对。无错对照 14 份均未产生修改。共 84 处命中，0 漏改、0 额外改动，14 条等价拆分保留。重开后 42 项尺寸的读数和显示值保持一致，378 个非受管模型空间对象的抽查字段保持一致，其中包含尺寸。最大端点偏差约 0.003 mm。再次运行无修改。原生 DWG 命令在 14 份改错图上复跑，操作与以上逐条一致。

外部原图另查同栋住宅四张 DXF 的墙线，模型方向覆盖率约 99.25%、98.89%、100%、100%。前两份保持待查。另一个 linkrods 试件的候选路径有约 0.657 mm 的累计不匹配，未进入修复样本。前期候选剖切失败时只在试验中选择可交叉验证的路径。已指定的工程剖切面不允许自行替换。既有中英文建筑样图的 14 份回读记录在新增样例三维参照下通过指定范围检查。

证据限于已验证的受管直线与选定的切面。不能据此推定通用误报率、未知模型识别率、全部制图标准合规或生产可用性。EN-A、DE-A、UK-A 保留项目版次确认。外部模型、原图和验收文件不进入软件包。

## English

AutoCAD 2024 plotted three versions of each A3 drawing after reopening. Each profile used a different model, two views and three native dimensions. Mechanical sheets include six full sections and one aligned section. Architectural sheets show horizontal and vertical IFC cuts. Regional profiles describe the requested output, independent of model origin.

Two whole lines and one interior segment were removed, three spurious lines inserted and one valid line split per case. The repair process received the model, registration and damaged DXF readback only. Independent grading matched operation, layer and both endpoints one-to-one. All 84 injected changes were corrected without additional edits. All 14 clean controls and equivalent splits stayed untouched. On reopen, 42 dimension readings and strings and selected fields on 378 non-managed objects including dimensions remained stable. Maximum endpoint deviation was about 0.003 mm. A second pass requested no edits. The direct DWG command reproduced the same operations across 14 cases.

Four further original DXF wall plans for one building had model coverage of about 99.25%, 98.89%, 100% and 100%. The first two remain on hold. An additional linkrods part had about 0.657 mm of unmatched length and was held outside the repair suite. Exploratory planes were screened before this controlled trial. Never substitute another plane for a specified project cut. Earlier bilingual architectural fixtures passed 14 scoped readback tests against their new 3D witness.

The results apply to selected generated straight lines and registered views. They cannot establish population error rates, arbitrary model recognition or full standards compliance. EN-A, DE-A and UK-A still require edition review. External drawings, models and private evidence are excluded from the software package.

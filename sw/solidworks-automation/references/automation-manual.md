# SolidWorks 原生自动化 / Native workflow

[任务索引](../../manuals.md) · [自动化入口](../SKILL.md) · [安装与环境](../../../docs/INSTALL.md)

以下命令供完整安装使用。PowerShell 中 `$run` 指向技能目录的 `run.cmd`，例如 `$HOME\.agents\skills\solidworks-automation\run.cmd`。Claude Code 用户将 `.agents` 换为 `.claude`。路径均为占位示例。

参考 [Delancy 的 SolidWorks 技能](https://github.com/delancy827/solidworks-skills/tree/33bc2c04e8105f1c85630170a95cec16c98a6284)及本项目验证记录。[MIT 许可](../LICENSE)

<a id="session"></a>
## 先确认会话和模板 / Session ownership

**触发**　首次启动、切换工作站、找不到模板或运行中断。

1. 将 `$run` 设为已安装技能的 `run.cmd` 完整路径，用 `& $run status` 核安装配置和本机桥。确认目标软件版本、Interop、模板类型和路径。团队模板、单位、投影法和图幅以本次项目为准。缺商业应用时只能执行对应的离线步骤。
2. 批处理前检查已有 SolidWorks 会话。[树重建入口](../scripts/tree190/RunTree.ps1)发现已有进程会停止。保留用户会话和未保存文档，先做输入与几何检查。不得杀进程、静默接管窗口或清空活动文档。
3. 启动时登记本次拥有的会话、文档、输出目录和临时首选项。异常后在 `finally` 恢复设置。核实未保存状态，只关闭本次创建且已保存的文档或本次独占的只读副本，正常退出本任务独占的会话，检查是否残留。

**停止条件**　会话归属不明、模板不匹配、输出目录已占用时停止写入。保留日志，下一次用新目录。

[会话、打开和保存检查](../../../native/Session.cs) · [实测环境](../../../reports/1.8.3.md)

<a id="build"></a>
## 由需求建模 / Studio plan and build

**触发**　有明确任务书，需要新的原生零件和关联视图。下方 `$run` 是已安装技能的 `run.cmd` 完整路径。

按[字段说明](../../../docs/INPUT.md)把给定值与推导值分开。先检查单位、投影、设计基准和孔位余量。`studio` 的字段输入覆盖转接板、法兰、台阶轴和开腔件。其他结构先单独规划，不要强套字段。

```powershell
& $run studio -Mode plan -InputPath "D:\Job\parts.txt" -OutDir "D:\Job\plan-A"
```

确认解析结果和同版原文一致后，在具备 SolidWorks、AutoCAD 且会话可用时，改用 `-Mode build` 并换全新目录。构建会运行原生建模、制图及核查。`status.json` 中 `REVIEW` 可对应退出码 2，`HOLD` 时查停止原因，不能只看退出码。

**核对**　对照 `jobs.json`、`model.json`、原生文件与 STEP。区分内部诊断页和正式请求的图种、数量及图签。[法兰 A3 布局脚本](../../../docs/FLANGE.md)只接受该教程指定任务。

<a id="edit"></a>
## 验证改参并回退 / Edit and reopen

**触发**　声明特征可编辑、方程联动或修复成功前。

- 先保留原件。在测试副本记录配置、基准、原驱动值、预期变化与不变量。找真实驱动，检查名称和可写性。切勿用覆盖文字模拟尺寸变化。
- 改一个独立驱动，重建零件、装配和引用图纸。保存时同时检查返回值、错误码、警告码和文件存在性。记录警告并追查，不能吞掉。关闭本次文档后重开，检查草图、实体、尺寸值及图面显示。
- 用原始要求独立生成预期或用批准的对照模型。比较双向实体差、孔心、包络和关联视图。再恢复原参数并复验，确认交付件没有被测试改动污染。

**实测陷阱**　GVC210 改动内外轮廓后体积变化互相抵消，双向实体差仍非零。只比总体积会漏掉变更。

[体积抵消案例](../../../reports/tree-1.8.2.md) · [四类零件的驱动回读](../../../native/FeaturePlan.cs)

<a id="step"></a>
## STEP 生成候选树 / Recover a candidate tree

**触发**　客户只有 STEP，希望能修改原生尺寸。先核来源摘要、单位、轴向、零点、实体数、相交和切除方向。

```powershell
& $run tree -Source "D:\Job\plate.step" -Name Plate -Profile CN-M -Projection first -OutDir "D:\Job\tree-A"
```

命令中的 `$run` 是已安装技能的 `run.cmd` 完整路径。该命令执行[完整原生流程](../scripts/tree190/README.md)，需要空闲的 SolidWorks。`CN-M` 与第一角仅为此例。检查 `plan.json` 能否用真实端面、闭环和圆柱跨度解释各操作。支持范围以[规划器](../scripts/tree190/plan190.py)为准，包括部分板件、孔槽、轴向销套及可证明的线弧等截面单件。

**重开检查**　比对 `native/geometry.json` 和 `native/hierarchy.json`。厚度测试使用副本。腰槽可能由腹部和两个端部构成，改长须验证三个特征。多实体初始装配按位姿固定，不代表已恢复配合。

**停止条件**　实体相交、面或孔归属多解、源文件变更、布尔失败、草图欠约束均须如实记录。不得将导入实体或拟合树声称为原始历史。

<a id="refine"></a>
## 细化候选树 / Refine a supported candidate

**触发**　已有 `tree` 的可信候选，需为受支持的轮廓补原生约束，或为底板与销套建立配合。先核同一份 STEP、`plan.json`、候选文档和输出隔离。此入口只接受已校准的 CN-M、第一角、毫米候选。普通矩形板不能仅凭配置相符就进入细化，先确认是受支持的轮廓件或销套装配。

```powershell
& $run refine --source "D:\Job\plate.step" --plan-file "D:\Job\tree-A\plan.json" --native "D:\Job\tree-A\native" --out "D:\Job\refined-A"
```

命令中的 `$run` 是已安装技能的 `run.cmd` 完整路径。仅经授权的变更试验才加 `--probe`。不得把探针值留在成品。检查新的 `manifest.json`、`native`、`et` 和 `views`，分开记录草图、配合、实体、原生图和导出图状态。失败目录不可复用。

**判别**　角点与圆弧可修改需另验切向条件。装配仅固定根件，核对每个实例的有符号位置和预期自由度。几何通过后仍要核对打印图。

[适用范围和探针](../scripts/tree190/refine182/README.md) · [输入限制](../scripts/tree190/refine182/upgrade182.py) · [实测结果](../../../reports/tree-1.8.2.md)

<a id="export"></a>
## 搬移与导出 / References and exports

**触发**　图纸引用错件、搬移目录、批量导出 STEP、DXF 或 PDF。

1. 冻结版次、活动配置、源文件摘要与目标格式。保留关联的 SLDPRT、SLDASM、SLDDRW。不要把同名改参件与原件混放。
2. 复制整组到新目录。独立会话先打开图纸，避免已载入的旧模型掩盖错误路径。逐视图核对引用文档、配置、比例、方向和丢失的标注。
3. STEP 重读后按零件或装配坐标核实体。DXF 对照原生投影，PDF 查纸幅、实际文字、引线、虚线和剖面。批处理逐文件记录失败，禁止在原件上覆盖修复。

**已知失败**　某些原生图输出 DXF 时椭圆被拟合为圆弧。保留原始导出的 `HOLD`。派生修正只在有原生路径和独立几何支持时另存并复验。

一次[高质量 DXF 导出](../../../reports/tree-1.8.2.md)仍丢失了部分隐线。先核原生视图可见性，再比对导出与打印文件。边计数未执行须标为未知。

[几何等价性报告](../../../reports/equivalence-1.8.2.md) · [搬移和先开图试验](../../../reports/sw-1.5.9.md)

<a id="handoff"></a>
## 工程 Token 与分项状态 / Evidence handoff

**触发**　增量复审、批量交付或模型、工程图和导出图结论不同。

- [只读采集](../scripts/engineering-tokens/capture.py)记录原生参数、系统米值、显示单位、实例变换、来源和配置。[共享记录](../../../shared/README.md)用于定位和复查。来源变更、未知单位、陈旧配置或引用断开时，不复用旧回执。
- 树检查、实体差异和纸图复审分开读。`PARTIAL` 表示树仍有未覆盖项，`REVIEW` 仅说明所列范围可供评审。`HOLD` 表示仍缺依据或存在问题，AI 回执未到标 `PENDING`。
- 对照本版 `visual.json` 的每个图块与尺寸。程序发现的问题不能因视觉复审未发现而清除。列出未决项、受影响文件和下一步所需证据。不可把手工确认或未执行项记成通过。

[安装实测](../../../reports/1.8.3.md)中，样板已无欠定义草图，独立设计目标仍缺失。两项状态必须同时交付。

[复审与授权](../../../cad/cad-draw-2d/references/review181.md) · [树验收实现](../scripts/tree190/hierarchy190.py)

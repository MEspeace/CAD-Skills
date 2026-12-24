# SolidWorks 1.5.8 · 原生局部放大与引线布局

使用前先读[图面检查规则](../solidworks-automation/references/mechanical/detail158.md)和[1.5.7 的环境与操作边界](../v157/README.md)。建议使用完整 MechanicalStudio 工作副本。该实现沿用 1.5.7 的 STEP 恢复、建模、保存事件和独立核验代码。需要 SolidWorks 2025、.NET Framework、Interop、Python 3.12、本项目 CAD 依赖、Shapely 2.1+ 及 Poppler。不得接管其他 SolidWorks 会话。测试模式只写新目录。

从 MechanicalStudio 目录调用。输入文件为授权目录下与标识符同名的 STEP。首个命令仅识别和规划，第二个命令实际建模、改参、回退、搬移冷开和故障复测，第三个命令对已生成的结果重复独立验收。

```powershell
$src = './runs/1.5.8/sw/candidates'
$cases = @('Core189=CN-M','OAM238=US-M','Core183=ISO-M','Core262=DE-M','Core255=UK-M','Core184=EN-M','Core193=JP-M')
./sw/v158/Run158.ps1 -Mode plan -InputRoot $src -Cases $cases
./sw/v158/Run158.ps1 -Mode test -InputRoot $src -Cases $cases -Result ./runs/1.5.8/sw/other-run
./sw/v158/Run158.ps1 -Mode verify -InputRoot $src -Result ../outputs/SW-158-local
```

online 模式对每个事件先做几何与打印复核，再更新 latest.json。仅对试验副本使用。watch 模式沿用旧版的手动会话机制，本轮未做连续手工编辑测试。未证实任意装配、自由曲面、动态孔位、修改孔数或剖切深度。图册使用打印图的视口定位，尺寸值来自工程图复核。检查结果仅为 REVIEW。

源 STEP 独立投影和实体体差是几何验收依据。主视中的圆和 B 文字须与计划索引一致，局部视图需独立通过源实体与圆柱交集的投影核对。带至少两个圆孔的等截面板是候选，优先选择首孔组中不带引线的同径孔附近。找不到可提取的孔群、引线通道或独立可核的局部图就停改。本轮并未自动做局部剖切。

See [the run report](../../reports/sw-1.5.8.md) for sample coverage and limitations. Native drawing detail B is a circular enlarged view. A-A is a separate full section. Solid geometry, linked dimensions, DXF paths and printed samples are checked again after reopening. No unattended production release.

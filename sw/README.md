# SolidWorks · 参数化建模与原生工程图

[安装指南](../docs/INSTALL.md) · [Installation](../docs/INSTALL_EN.md) · [重建实测](../reports/tree-1.8.2.md)

[sw-designer](sw-designer/SKILL.md) 负责确定基准、特征顺序、驱动尺寸和装配关系。[solidworks-automation](solidworks-automation/SKILL.md) 调用本机软件，把方案建成可修改的文件，保存、重开并核对实际响应。

## 按问题查手册 / Look up a task

[中英文主题目录](manuals.md)按设计、建模、接口、装配、图纸反建和模具分组。需要某一项时才读取相应小节。用已安装的入口查询，不会启动 SolidWorks。如果提示没有 `manual` 命令，说明装的是旧版，重新下载并运行 `Install.cmd` 即可。

```powershell
$run = "$HOME\.agents\skills\solidworks-automation\run.cmd"
& $run manual --find 配合
& $run manual instances
```

上例先查目录，再读“同规格零件错位”。Claude Code 把 `.agents` 改成 `.claude`。只有源码时，可在仓库根目录运行 `python sw/manual.py instances`。省略主题会列出目录，指定不存在的主题会报错。

Choose a topic from the [index](manuals.md), or search with `manual --find mates`. Use `manual instances` to read the repeated-component check. It reads local documentation only. The separate `tree` command below performs native reconstruction.

## 选择输入

- **有尺寸。** 先按[任务输入格式](../docs/INPUT.md)整理要求，检查单位、孔距和剩余壁厚。
- **有 STEP。** 用[STEP 特征重建流程](solidworks-automation/scripts/tree190/README.md)识别可重建的轮廓和孔。指定原点、投影法和配置，核对源实体与重建结果。
- **已有候选工程。** 用[约束与配合工具](solidworks-automation/scripts/tree190/refine182/README.md)处理支持的面板和销套装配。检查配合自由度和改参后的实际位置。

使用完整安装时，两个客户端都可以从任一已注册技能的 `run.cmd` 调用这些命令。Claude Code 将示例中的 `.agents` 改为 `.claude`。

```powershell
$run = "$HOME\.agents\skills\solidworks-automation\run.cmd"
& $run status
& $run tree -Source "D:\Work\plate.step" -Name Plate -Profile CN-M -Projection first -OutDir "D:\Work\result"
```

使用新的输出目录，保留同目录的原生引用。建模前保存并关闭自己的 SolidWorks 会话。`native/hierarchy.json` 记录特征树和几何检查，`review181` 按文档保存图面核对结果。草图完全约束和装配运动是两个不同的检查项。STEP 特征重建只支持部分结构，无法还原原始设计历史。公差与功能约束需要项目依据。

## English

Use the design skill to specify datums, feature order, dimensions and intended motion. The automation skill builds native files and verifies them after reopening. The example uses the installed bridge to reconstruct a supported plate from STEP. Supply a fresh destination and keep related native documents together.

Check `native/hierarchy.json` for geometry and tree coverage, then inspect the per-document evidence in `review181`. STEP reconstruction supports selected geometries. It cannot recover the original design history. Supply evidence for tolerances and functional constraints.

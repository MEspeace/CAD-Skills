# SOLIDWORKS 原生约束与配合重建 · 1.8.2-local

此后处理器仅接收上一级 [RunTree.ps1](../RunTree.ps1) 生成的可信本地候选及同一份 STEP。现已在两件 CN-M 第一角等截面面板和两套单底板、销、隔套装配上实跑。适配器拒绝其他未经验证的配置。先确认用户没有打开 SOLIDWORKS、模型与图纸同目录、Windows 安装路径及本机受信输入。用独立新目录保留候选、最终图和测试副本。

## 使用

以下命令从 MechanicalStudio 根目录或包含 cad、sw 与 shared 的完整源码包根目录执行。Python 使用原模型环境并能导入 OCP、NumPy 和 EngineeringTokens。将占位目录替换为本机实际来源。默认的 SOLIDWORKS 2025 路径可通过 build.ps1 的 -Install 指定。

```powershell
$scriptDir = './sw/solidworks-automation/scripts/tree190/refine182'
$env:PYTHONPATH = "$PWD/shared;$PWD/../EngineeringTokens;$PWD/cad/cad-draw-2d/scripts"
& "$scriptDir/build.ps1" -OutDir ./runs/sw182bin
python -B "$scriptDir/upgrade182.py" --source ./panel.step --plan-file ./runs/candidate/plan.json --native ./runs/candidate/native --out ./runs/refined --bin-dir ./runs/sw182bin
```

- 默认先生成新副本并经 SOLIDWORKS 保存重开，再按源 STEP 做独立实体核验，读回 ET，绑定原生投影、DXF 与 PDF。用户授权做试验后可加 `--probe`，只在 edit 子目录中外加改参对照。板件试验为每个受支持复杂轮廓的第一条圆弧增加 0.1 mm，装配试验为第一个隔套增高 1 mm。几何无此余量时可能停止。不要把试验尺寸当作生产依据。
- `manifest.json` 只说明树、配合和几何的核验状态，仍需进行纸图审查。若程序中途停止，不使用未完成目录，另起新目录重试。`candidate` 是中间稿，`native` 是重开后的输出，`edit` 只存故障与改参样本，`et` 提供原生驱动值和装配引用，`views` 提供投影和源文件摘要。原始工程图和模型应一同保留，任何实际搬移后须重新核查指向。
- 每个轮廓用原生角点 X、Y 和圆弧半径约束。半径变化会保留弦端坐标，不自动维持历史切向关系。有限定意图、圆角和相切要求时另核。零件检查要求所有草图为完全约束状态，原生关系中不得使用固定对象或锁点代替尺寸。遇到半圆、含样条、不可唯一定位的轮廓时停止。
- 装配端只支持能唯一匹配的共轴销套和完整轴向接触面。锁定一块底板，恢复成组同心与重合关系，销和隔套保留自由轴向旋转，不添加未说明的运动锁定。配对依据是几何和候选位置，原作者历史顺序和功能配合无法据此证明。若原生重开提示 32，需重建并检查待重建状态已消除。
- 组装完整绘图验证包时保留 NativeRead.exe 的每个原生提取结果，使用 views182.convert 做受控解析。GetPolylines7 不是完整隐藏线清单。原始项数与解析数不一致、显示风格未校准、引用失效或摘要漂移均停审。快速模式下单独的可见边计数字段为 -1，仅表示额外枚举未运行。

## English

Build the local x64 readers and run the commands above against a trusted 1.8.1 candidate, a matching STEP, and a fresh output directory. Only the calibrated first-angle CN-M layout is supported here. The optional `--probe` exercises isolated changes to arc radii or a sleeve height. The final native folder, the candidate and the changed examples are separate.

The profile solution adds driving vertex coordinates and arc radii. It does not lock sketch geometry. Chord endpoints remain fixed by their dimensions when a radius changes. This is a synthetic constraint scheme and does not recover unknown tangent intent. For pin-and-bushing stacks only one base is fixed. The concentric and coincident mates keep each cylindrical component free to spin unless engineering evidence justifies a lock. The method does not infer original fits, loading or assembly history.

Verify linked drawing references after moving the project. Check the rendered sheet, DXF and native evidence together. A negative edge count means optional enumeration was not performed. A geometry review is never production approval.

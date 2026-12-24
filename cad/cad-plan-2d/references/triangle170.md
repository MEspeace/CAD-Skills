# 1.7.0-local · 先建模再出图 / Model-first mechanical workflow

## 先选证据路径 / Choose an evidence path

机械新图统一从 `cad-draw-2d/scripts/mechanical170.py` 进入。确认原文版本、单位、方向、地区配置、设计基准和授权范围。先保存、重开实体，再由实体生成轮廓、遮挡、剖切和特征定位。二维只负责表达和标注。直接写二维线段、示例脚本、旧版程序及手工描图不能取得本版校核结论。建筑流程保持独立。公差、工艺、余量和表面处理只来自任务依据。

Use the mechanical entry point for new work. Freeze the source, units, datum, projection and profile. Persist and reopen a solid before deriving geometry. Native drafting, layout and annotations follow the model. Legacy commands and raw 2D sketches carry no acceptance in this workflow. Process choices require explicit instructions.

1. **有原文**。先按[输入范围](brief161.md)确认矩形毛坯、正面互不相交的圆孔、盲孔、柱形沉孔、直槽、切角或边缺口。独立阅读器必须也能解释全文。没有证据的结构、背面加工、歧义位置或标注要求停改。输出 `recipe.json` 记录毫米特征、原句号和方向，`plate.step` 为实体。`before.json` 记录成图前复验。任何修改重新建一版。
2. **只有模型**。将 STEP 保存为几何快照，再次读入并按体比对拓扑、体积、质心和边界。主图、阶梯剖视、实体索引或特征尺寸表、曲面抽样、放大页均以实体为准。先评估打印比例和文字冲突，必要时拆成连续分区并核对搭接。原始设计意图与装配配合未知，标 `PARTIAL`。
3. **只有旧图**。原 DWG 留作原始证据。先恢复有足够约束的三维候选，核对投影法、尺寸链、剖切符号、隐藏线和局部索引。存在多解时保留差异，禁止以自己恢复的投影作为独立原始依据。这里尚无通用 DWG 反建命令。

With a supported bilingual brief, save the feature recipe and STEP. Verify the solid before creating ink. With STEP alone, rebuild an exchange snapshot and compare each solid before drawing. An assembly register records bodies and placements, without asserting mate history or BOM intent. A sole drawing remains evidence for reconstruction. Preserve alternate interpretations and hold unresolved depth or topology.

## 执行与重核 / Run and verify

在绘图技能的 scripts 目录中运行。需要Python、OpenCascade（OCP）、ezdxf、NumPy、Shapely、Poppler、AutoCAD Core Console 和本地编译的 CadReview14.dll。目录必须全新。命令中的第一角或第三角和单位适用于示例，应按任务明确指定。

```powershell
python mechanical170.py brief request.txt --profile CN-M --projection first --out job1 --dll ../native/build/CadReview14.dll
python mechanical170.py brief request.txt --profile CN-M --projection first --out job1 --verify
python mechanical170.py step part.step --profile US-M --projection third --out job2 --plan-only
python mechanical170.py step part.step --profile US-M --projection third --route job2/route.json --out job3 --dll ../native/build/CadReview14.dll
python mechanical170.py step part.step --profile US-M --projection third --route job2/route.json --out job3 --verify
```

- [原文独立读取](intent170.md)分别核对 STEP 和 DWG 原生回读。[几何校核](projection170.md)直接比较 STEP、回读线迹、尺寸与 PDF。分支只接收相应证据。两条原文路径共享一套独立阅读器，仍可能共同误读。重核须使用留存的外部原文。保存原始 DWG、DXF 回读、实测表和打印件，任何一份发生变化都须重新验。
- 在同一视图和线型内，合并前检查重描。区别可见与隐藏、装配接触共边、剖切边界和放大图重复表达。可见线与剖面用另一种几何算法交叉验证。外来样本隐藏线重新读取 STEP 并重新取样，仍共享 OCCT 隐线消除内核。模型毫米内以 0.009 mm 邻域判断，单处未覆盖超过 0.012 mm 则停。阈值属于软件判据，不构成生产公差。PDF 取样存在盲区。
- 总结论以 `decision.json` 为准。`PLAN_ONLY` 退出码 0，`HOLD` 为 1，`REVIEW` 为 2，`PARTIAL` 为 3，全部 `approved=false`。缺证、混版或失败不放行。两项失败的共同端仅提供核查线索。模型与图纸同时错，仍要以批准的原文、图号和版次追溯。没有明确依据，保留证据双方。
- SolidWorks 按特征清单建立原生草图，导出后需按前表面坐标系配准。仅有 STEP 不提供原生历史。多体模型不恢复装配约束。板厚改动的试验不能代表任意形状变更。

The text readers share a separate interpretation and can agree on a misreading. Each pair uses only its endpoints. Recheck retained native DWG, readback, measurements and the print against the external source. The STEP-only hidden-edge test reuses the OCCT HLR kernel with separate sampling. Numerical test thresholds are not part tolerances. The AI reviewer checks the evidence by default. Human review is optional. PARTIAL means geometry only. A common endpoint of two conflicts is a lead, never a decision to change the original.

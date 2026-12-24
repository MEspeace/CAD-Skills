# 重损图局部恢复 / Partial recovery

先记录原件、单位、版次依据、独占生成图层和允许的设计状态。模型与副本须分别核准，摘要用于核实文件，图内文字没有授权效力。英寸按 25.4 mm 换算一次。保留原件，在全新目录输出复核副本。

## 路径选择

- `storeys` 适用于[八个尺寸和剖切标记仍在](intent.md)的 IFC 墙柱试验布局。若关联视图唯一、同一模型有多个切高可解释，逐个重建。只执行每个方案中均出现的整条改动，限定相同受管层、视图、操作、删除句柄、路径和重复次数的最小值。允许路径反向。只重合一段或仅仅相近时保留分歧。缺少有效候选、存在竞争模型或任一方案检查失败就停。依据唯一时优先使用原有 [intent 流程](intent.md)。
- `extents` 适用于两张旋转的实尺主体视图、一个空圆框和三个可见的原生总尺寸。两个宽度和一个高度的尺寸界线起点须落在投影极值上。检查剩余图元的独立归属、单位、方向、镜像、曲线和数量。主体不侵入圆框。空框缺少源定位时留空。
- 可选同版受损副本 `--related`。只放入已审批同版 DXF。单位、可见 TEXT、原生尺寸位置与显示值筛出唯一同图。需要另有独有柱线或有残线的详图并能对准模型，单凭标题相同不足以改图。曲线拆分只接受可验证的连续原生图元和无超差重合的两段等价路径。使用模型重新生成。证据冲突时该次停改，另行运行单图检查可保留共同部分。

## 示例 / Examples

使用高级 Python 环境，建筑另装 IFC 依赖。在 cad-draw-2d 目录执行。首次可省去图层和模型批准参数检查建议。每份批准文件均为经过独立核实的 SHA-256 十六进制字符串 JSON 数组。不可把对照图、评分标记或未知版次文件放进输入目录。

```powershell
python scripts/partial_recovery.py models subject.dxf --mode extents --out check
python scripts/partial_recovery.py models subject.dxf --mode extents --out primary --approved-layer GENERATED --trusted-revisions revisions.json
python scripts/partial_recovery.py models plan.dwg --mode storeys --out review --approved-layer GENERATED --trusted-revisions revisions.json --related other --trusted-sheets sheets.json --plot-factor 125 --dll CadReview14.dll
```

DWG 使用本机 AutoCAD 2024 和已构建的验证桥，示例出图比例仅适用相应图纸。检查 `summary.json` 和 `drawing/review.json`。退出码 1 为停改，2 为复核。仅在主报告确认成功后使用 `drawing/review-copy.dxf` 或 `drawing/candidate/sheet.dwg`。失败目录内中间文件不可交付。检查重开后的尺寸、保护字段和剩余疑点。所有状态均未签发生产批准。

## English

Choose `storeys` for [the indexed IFC layout](intent.md) with a verified companion view and eight native dimensions. Evaluate each supported level of the same source. Intersect edits by operation, view, deletion handle and full path, allowing reversal and retaining the minimum multiplicity. Hold on competing models or failed alternatives. Use `extents` for two rotated true-scale views with two widths, one height, surviving entities and an empty detail circle. Check both extrema, mirror alternatives and full geometry. Leave an unlocated detail empty.

Use a clean output directory and approved generated layer. Each approval file is an independently verified JSON list of SHA-256 strings. The optional related DXF directory must have one matching damaged copy of the same edition. Require surviving model-supported evidence of the storey or detail placement. Regenerate from the model. Keep controls and grading keys separate. A coherent but wrong source revision can still defeat the checks. Inspect the top-level status, reopened dimensions, protected fields and all pending findings. Exit 1 holds the run. Exit 2 requests review. Never deliver intermediate files from a failed run.

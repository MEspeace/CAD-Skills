# 1.6.3 面级覆盖核查 / STEP face coverage

适用于七个机械配置及多实体 STEP。先按[原孔位页说明](bore162.md)核对图号、配置、单位和设计版次。主图、局部图及附页必须能追溯到同一模型。先从 STEP 清点全部实体与面，再对照识别记录和已经保存重开的实际图纸。仅检查已识别项目会漏掉识别器没找到的结构。

## 操作与状态

1. 使用 `cad-draw-2d/scripts/coverage163.py` 的 `inventory(step)` 独立读取模型。实体顺序跟随 `derive14.load`，每个实体内的面按 `mc_geo.sub(..., TopAbs_FACE, ...)` 从 1 编号。用文件 SHA-256、实体号和面号联合定位。不同实体上的同号面分别记录。文件变化必须重建，不能把旧面号直接套入新模型。
2. 核实 `bodies`、`total`、`body_faces`、`kinds` 和 `area_mm2`。逐面保留几何类型 `kind`、面积、质心及几何范围分类 `scope`。解析失败、无效实体、游离面或游离边停止。装配体只统计各实体几何，不能据此认定配合、工况或装配合格。
3. 从实际图纸回读标识、尺寸、位置、视向和图元，核对原生图纸与版次。形成每个实体面一条证据，传给 `assess(step, rows, sha256, readbacks=None)`。同一面跨页表达时，指定主证据页，在依据说明中记录其他关联。调用方负责验证图元与面的对应，不能仅用文件摘要代替几何复核。
4. `DRAWN` 只用于有对应回读证据的实画项目，需正整数 `page` 和 `readback_sha256`。可将 `readbacks` 设为从页号到实际回读文件路径的字典，逐页复算摘要。省略时仅检查调用方提供的摘要格式和同页一致性，`readback_files_verified` 为 false。不能拿数值示例或占位摘要申报实画。
5. `IDENTIFIED` 表示有识别依据但没有完成图面验收。`UNSUPPORTED` 表示缺少依据或未覆盖。每行需提供非空 `evidence`。缺行自动补为 UNSUPPORTED，并增加 `missing`。混版、重复、越界、类型冲突或无效回读信息均拒收。
6. 同时报告各状态的面数 `counts`、面积 `areas_mm2` 和未覆盖面号。任一面未取得实画证据，全件返回 PARTIAL。即便全部面都有回读证据，也只返回 REVIEW，`approved` 和 `complete_design` 始终为 false。完整的面登记不足以证明功能尺寸、加工工艺、内部通道、装配干涉和制造要求正确。

```python
from coverage163 import inventory, assess

book = inventory(step)
# Populate verified_rows from a separate drawing audit. An empty list leaves every face unsupported.
ledger = assess(step, verified_rows, book["sha256"], readbacks=page_files)
pending = [r for r in ledger["faces"] if r["status"] != "DRAWN"]
```

## 孔壁、局部弧与旧入口

- 对圆柱在实际修剪域取点，检测半径内外两侧的实体材料。有两个一致的局部见证才记录 INNER 或 OUTER。反向面标记、外形相似和公称直径均不能单独证明孔、通孔或盲孔。世界轴向量、垂足坐标和半径统一按毫米计算，英寸显示另行校验。
- 同实体内合看同轴、等半径并存在共同轴向区间的修剪片。参数宽度仅筛选候选。选取中间及必要时四分位截面，在真实修剪域沿圆周检查 48 个位置。`sampled_ring` 只证明所采样的截面，不能证明整个圆柱面连续、内腔无芯、两端开敞或深度已知。薄板中的斜壁可能没有完整垂直截面，仍须列出。
- 只有两端半圆柱共用两个相对的平面切向侧壁时才记录槽端候选。参数接缝把一个槽端拆成多个面时，还须核对同轴范围和公共边。零散弧面在 `INNER_PATCH` 等类别中单列。不能把四个不同圆心的 90° 圆角相加为圆孔。
- 旧版 `bore162.build`、`bore162.plan(..., step=step)` 与 `borecheck162.check` 都要求源 STEP 和有效的面登记。遇到遗漏的非主轴内壁、围合候选、槽端、材料不明或内芯风险，停止输出或拒收。旧入口的 REVIEW 仅覆盖主轴孔段和已验证槽端定位。用 `legacy_scope(step, register)` 查看活动面、剩余局部圆柱片和暂停原因。新生成的旧式定位页附带 `face-scope.json`，再次校验仍重读原模型。

## English operating notes

Start from the STEP, never from the list of recognized features. Identify each face by source SHA-256, one-based body and local face index. Rebuild after a revision. Preserve surface type, area, centroid and material witnesses. A circular edge, a reversed cylindrical surface or a sampled ring cannot prove a bore, opening direction or usable depth. Combine coaxial trimmed walls only where their axial intervals overlap. Test actual trim membership at 48 angular locations. Slot candidates require two semicircular ends with two shared opposing tangent planes. Check shared edges when an end is split by a seam.

Use one evidence row per body and face. DRAWN requires a verified drawing reference, positive page number and readback SHA-256. IDENTIFIED records recognized geometry with no verified drawing. Unsupported or omitted faces remain UNSUPPORTED. Pass a page-to-file map to recompute readback hashes. Without this map, the caller supplies the digest and remains responsible for its verification. Always inspect native geometry, labels and witness points separately. Repeated identities, mixed revisions and contradictory page hashes are errors.

Report counts and areas for every state. Any undrawn face gives PARTIAL. Even a complete ledger returns REVIEW only. The legacy location command rejects missing oblique walls, possible closed internal walls, unresolved slot ends and core conflicts. A legacy review covers only the declared location sheets. Check design, fit, process constraints and drawing completeness separately.

## 拆分槽端专项补证 / Split slot ends

`slotcheck163draw.make(step, key, title)` 限经验证的单实体、Z 向水平长槽与本轮两个配置。由真实 XY 平面与实体求交，仅截取能独立核对的局部区域。两端分别给出支承直径及圆心坐标，另以原生尺寸标出中心距。记录局部截面 Z，不将其解释成槽深。保留原图 HOLD。

使用 `slotcheck163.verify(step, profile, folder, groups)` 从原始面号和另一种截交算法独立核对。若窗口包含相邻孔肩、空腔被误填、外部材料漏填或界线落点变化，则暂停。重开后的 HATCH 边界正确不代表 PDF 的孔内必然留白。带内环填充必须检查打印效果，必要时在不增加轮廓线的前提下对真实材料分区填充。

Restrict these supplements to the tested single-solid XY sections and horizontal slot axes. Check independent section edges against reopened outlines and witness origins. Inspect printed void and material regions in addition to DXF hatch boundaries. Preserve the original hold. A section elevation is not a verified slot depth.

# 1.4.7 单图实测 / Single-sheet trials

[运行与限制 / Commands](../cad-draw-2d/references/single.md) · [审图计划 / Review plan](../cad-plan-2d/references/single.md)

## 受控制图

14 个外部样本分别按七种机械、七种建筑配置制作 A3 试验图。机械取四份 DXF 及三个 STEP 可见投影。建筑取七份外部平面图中的主要几何，其中一份取多图纸中的一个区域。按实测范围，保留曲线的离散路径，展开适用的图块，不保留原有全部符号及属性。试验时另外绘制同型声明、左右手、母图索引、局部框、配作件或套管及七项原生尺寸。它们不代表原设计要求或标准指定尺寸。

受损图上三个同型对象分别缺失不同区域，同时删空详图，加入重线、偏移线、错孔并删除接口孔。恢复时每个目录只有一份图，外部另给受管层和模式授权。没有使用模型、同版副本、完整图或故障表。对同一批已选样本调试后回归。完整图仅用于查误报和事后评分。

| 配置 / Profiles | 故障 / Faults | 修对 / Correct | 误修 / Wrong | 未修 / Left |
|---|---:|---:|---:|---:|
| 机械 / Mechanical | 2,565 | 1,557 | 0 | 1,008 |
| 建筑 / Architectural | 4,326 | 2,205 | 0 | 2,121 |
| 合计 / Total | 6,891 | 3,762 | 0 | 3,129 |

恢复同型主体 2,898 / 5,713，局部图 680 / 994，约定接口 184 / 184。剩余 3,129 项包括主体缺线 2,509、详图缺线 314、偏移线 236、重线 70。没有完整修复的图。14 张完整对照图无额外改动。AutoCAD 2024 实际生成、打印、重开 42 张受损、修复及对照 DWG。四例另跑 DWG 直接入口。按操作、视图、图元形状及数量一一配对，机械阈值 0.01 mm，建筑 0.05 mm。复查指定保护字段、尺寸读数与显示文字，重跑未产生二次改动。

另做 252 个反例，全部在推导阶段拦截。两个视图有相同的孤立错误开口线时，初版在 14 份样本上均提出错误补线。增加端点和结构核对后，14 例都保留疑点，未再提出这类错误补线。相连或闭合的相同错误仍有风险。

## 外部原图

直接破坏 14 份外部 DXF 副本，其中 11 份和受控图同源，两组共 17 份不同文件。与 CAD142 至 CAD146 目录的 1,728 个不同文件逐一核对 SHA-256。未增加同型声明。删去部分对象并加入重线和偏移，按展开后的可识别几何计 4,711 项故障。只读提示命中 355 项，包括重线 197、偏移 126 和墙体边界 32。两项提示未配对，4,356 项未定位。未损坏的外部原图也产生 286 项建议，未确定原始设计意图，不能解释为真实错误。对称性在这批重损原图上未独立找回缺线。没有修改外部原图。

## English

Four mechanical DXFs, three STEP projections and seven architectural DXFs supplied the 14 controlled studies. Their handedness, mating patterns, dimensions and detail labels were added for testing. Each run received one damaged drawing, a permitted layer and a pattern confirmation. There was no peer drawing or reference model in the recovery input. The same selected fixtures were used for development and regression. All 42 DWGs were plotted and reopened in AutoCAD 2024. The 3,762 correct repairs include 2,898 main-view edits, 680 detail edits and 184 interface edits. All 14 repaired sheets still need review. All 252 negative checks held. The 14 paired-isolated-error tests exposed a flaw that was corrected before the final run. Shared connected errors remain a risk.

In a separate read-only stress trial on 14 unadapted DXFs, 355 of 4,711 injected faults were located, two suggestions were unmatched and 4,356 faults were missed. The original drawings also produced 286 unverified suggestions. Eleven sources were shared across the two trials. Results do not certify regional compliance, completeness or suitability for production.

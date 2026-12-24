# 1.4.4 本地核验 / Local evaluation

[执行入口 / Commands](../cad-draw-2d/references/raw.md)

主测为同源受控试验。机械取 build123d、FreeCAD-library、KiCad 的 7 个 STEP，建筑取 DataSetSchependomlaan、xBIM、opensourceBIM 的 7 个 IFC。每个配置两份模型混排，再加一个圆形局部放大。图纸去除零件号和视图关联，几何统一随机命名图层，图元次序打乱。共 42 个视图、14 个局部图，放大 1.4 至 4.4483 倍。美国两配置使用英寸。各体系用于项目配置，不能由此推出全部标准已满足。

识别进程只接收每个专业 7 份匿名原始模型和随机编号的受测图。每批即时生成候选，不使用出图记录或持久化视图库。出图与检查共用一部分投影和分段实现。已知控制图不参与配准。样本与视图经过可计算性筛选，初筛有求交不一致、格式不支持和超时的额外模型。损伤规则有固定随机种子。经历错误分析和修正后在同一批输入复测，结果属于回归试验。实际客户泛化率未知。

| 组别 / Cohort | 范围 / Scope | 结果 / Result |
|---|---|---|
| 对照 / Control | 14 张 | 未修改 / Unchanged |
| 大面积分散改错 / Distributed damage | 整图按线长删除 30.5% 至 42.5% | 2,449 项全部命中并修复，误修 0 |
| 视图真实重叠 / Overlap | 复用原有错误，另移至 543 个交点 | 14 张重开验证通过，不重复计分 |
| 整片擦除 / Severe | 删除 75.5% 至 86.2% 的线长，局部图全空 | 4,568 项中定位 3,005，漏报 1,563，误报 0，全部停改 |
| 反例 / Negative checks | 每配置 7 项 | 98 次均拦截 |
| 原始外来图 / External drawings | 1 份机械 DXF、4 份建筑 DWG | 机械图提出 90° 候选，五张均未写回 |

每张保留对照、受损、修复、重损、交叠和交叠修复六种 DWG 与打印页。主测按位置、操作及图元几何一一判分。比较重开图的图元重数及双向轮廓、42 个原生尺寸与 322 个非受管对象所选字段，尺寸计入对象数。1,856 个缺失图元、467 个错位复制、84 个额外斜线和 42 个反向重合图元分别计分。机械、建筑几何匹配距离为 0.01、0.05 mm。初版曾漏掉两个只相差 0.00004 mm 的近邻替换动作，改为在容差比对前先匹配精确对应关系。重损组未确认的区域只输出疑点，1,446 个漏报来自完全被擦除的局部图。其余 117 个来自不够可靠的整体视图。无自动签发。EN-A、DE-A、UK-A 保留项目版次核对。

## English

The local trial used seven STEP and seven IFC models from multiple repositories. Two different models and a circular detail shared a randomized layer on each sheet. The 42 views had independent planar rotations, with detail magnifications of 1.4–4.4483. Each discipline's seven raw models were anonymously supplied at runtime. No saved poses, cutting manifests, keyed control sheets or answer files were used by the matcher. Geometry generation and recognition share some projection and segmentation code. Models were screened and inputs were retested after fixes. These are regression results, not population estimates.

All 2,449 controlled edits were recovered on the 14 distributed-damage sheets. The separate overlap tests reused these errors and introduced 543 intersections. All 84 DWGs across six states were reopened and plotted. Severe erasure left no detail content. It localized 3,005 of 4,568 missing entities as tentative suggestions. All 14 sheets remained on hold, with 1,563 missed entities and no unmatched proposed locations. All 98 negative checks blocked edits. Four unrelated architectural DWGs and one external mechanical DXF remained read-only. A 90-degree mechanical placement was only a candidate. The tests cover selected geometry, not full regulatory compliance or production approval.

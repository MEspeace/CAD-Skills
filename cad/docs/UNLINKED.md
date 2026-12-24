# 1.4.3 本地测试 / Local verification

[操作与边界 / Use and limits](../cad-draw-2d/references/unlinked.md)

本机关联测试使用 AutoCAD 2024。每个地区专业配置取一份不同外部模型，按项目试验剖切面出图。机械 7 份 STEP 来自同一开源打印机项目。建筑 7 份来自 Web-IFC 与 Bonsai 等示例。样本来自预先检查过的模型和切面，多个模型共用同一来源。配置决定输出样式，不代表模型的产地或认证。

| 地区 / Profile | 机械 STEP | 建筑 IFC |
|---|---|---|
| CN | Y rod holder | Wohnung |
| ISO | Y belt idler | Duplex |
| EN | Extruder idler | Example structure |
| DE | IR sensor holder | Bonsai house |
| UK | Y belt holder | House |
| US | Y belt tensioner | Tested sample project |
| JP | LCD knob | M3D-CON |

三维模型和视图登记单独生成 15 份几何库条目。受测图去除模型编号，两个视图合并在一个随机命名层内。原图文件名和登记文件不传给匹配器。每张删除直线和多段轮廓各一，挖去一处线段中部，添加一条反向重合线、一条完全落在既有直线内的短线、一条多余斜线及一条多余的原生弧、样条或椭圆。另保留一处跨层重合和一处等价拆分。未知图的修复权限限于测试中已确认的独占层。每份对照、改错、修复各重开一次，保留 42 份 DWG 及其打印和读回文件。

- 14 份正确关联，98 处已知错误都对应到正确操作和位置。14 份对照无修改。按预设操作一一比对，误修和漏修均为零。近邻提示不计为错误。保留 42 项原生尺寸和 392 个非受管对象的指定字段，尺寸计入对象总数。再次检查未提出修改。
- 另测 14 份旋转平移图和 56 次应拦截的镜像、无候选、同分或比例错误。测试均符合预期。上述附加试验使用读取的 DXF 在内存中改变条件。6 份无对应模型的外来 DXF 均暂停，3 份因单位不在支持范围。
- 原生恢复专项使用两张外部图的几何层和一个合成样例，事先指定本地控制副本为同版矢量底图。恢复 7 个原生图元，重开核对图元类别，样条另查控制点、节点和权重。主测试的多段轮廓保持多段线表达。
- 历史住宅 L0 壁炉按来源支持的半径 600 mm 在原切高 1200 mm 重算。L1 两扇窗在 4700 mm 与窗台共面，按接触处保留材料的截面约定处理。两层保留原始 IFC 差异，独立重算墙线后双向一致。原始文件未改。连杆在全剖材料遮挡分类后通过。附加的局部缺曲线和多线测试修复 3 处。另一张极端破坏图超过差异上限，含低于阈值的细小线段，整体暂停而未改图。
- 结构筛选阶段另有候选存在几何缺件、超出范围或不同求交方法不一致，未纳入主试验。实际工程不得通过更改指定切高取得通过。建筑检验选定类别与切面，未覆盖完整建筑施工表达。EN-A、DE-A、UK-A 保留版次审核。试验不能估算任意客户图纸的准确率。

## English

Each regional and discipline profile used one different model. The seven STEP parts came from one printer project. Seven IFC building examples used selected element classes and horizontal and vertical cuts. The trials are conditional on screened views. Two views shared a randomized layer, without a model tag. A 15-entry geometry library was computed from source models and selected views. The matcher received no control drawing or grading key.

Each sheet had a missing line and chain, an internal gap, a reversed duplicate, a redundant shorter segment, a surplus diagonal and a surplus native curve. A split line and a legitimate coincidence on another layer had to remain. All 98 edits matched the expected operations and locations. No extra edits and no missed repairs were observed on the 14 main cases. All controls remained unchanged. After reopening, 42 dimension values and selected properties of 392 protected objects including dimensions agreed. Second passes requested no edits.

Additional in-memory tests passed for 14 quarter-turn translations and 56 intended holds. Six unrelated DXFs were held, three for units. Seven native objects were independently restored from aligned reference vectors. Spline control points, knots and weights were checked. The main 3D-derived chain tests use editable polylines.

Two historical wall plans were reconciled using the authored arch radius and a coplanar sill convention. Raw IFC differences were retained. Solid section occlusion resolved the prior linkrod discrepancy. Three additional local changes were repaired. An extreme-damage case remained on hold. Early candidates with incomplete geometry or inconsistent cut results are outside the main trial. These are scoped geometric tests. No release, production approval, general accuracy claim or complete standards certification is implied.

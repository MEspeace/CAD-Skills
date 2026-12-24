# CAD 1.5.4 · 本机验证 / Local evaluation

## 来源与测试口径

AutoCAD 2024 实际生成和回读 164 张主图。其中 139 张基础图先行生成，核对最终方案中的源摘要、几何、原生表格、尺寸和文字均相符后逐张复验。另增加 25 张工艺路线、装配接口、节点及联合截面图。全套 21 个输入由最终命令从源模型重新计算并核对。另有 15 张独立专项图、21 张故障 DWG 和 21 份正常重打 PDF。

主样本覆盖中国、ISO、欧洲 EN、德国、英国、美国和日本的机械与建筑配置。七件 STEP 单件、七套多实体 STEP、五个 IFC 和两张建筑平面 DXF 来自九个仓库。补充四份外部 IFC，分别是同一建筑的结构和暖通文件、配筋模型及通风系统。25 份输入的 SHA-256 互异，按大小与散列排除旧库 9,058 条文件记录中的相同文件。类似设计不同版次仍可能出现。按专业选择不同输入，不是每份文件跑遍 14 个配置。场景经过预检，部分其他候选因无法确认截线、墙线、内部点或超时停止。

| 项目 | 观测结果 |
| --- | --- |
| 图纸 | 290 个视图，13,028 个视图图元，352 个原生尺寸。可见线打印采样 1,770,768 次 |
| 孔与轴 | 64 组孔轴、78 段柱面。12 段中断或相交，1 段无可用轴向入口 |
| 刀具模拟 | 8 段中 5 段有候选、1 段缺规格、2 段待核。5 个刀具与方向组合被刀柄包络排除。模拟库仅用于回归 |
| 装配 | 41 个实体，122 对，25 对实际共同材料，12 对接触候选，38 组接口列入复核。未修改装配位置 |
| 节点 | 13 个代表节点、23 个局部视图。层厚核查 7 项相符、1 项冲突、1 项缺表。二维平面无高度推断 |
| 三专业住宅 | 建筑、结构、暖通同一项目。5 组近邻候选中 3 项接触，2 项实体分离。保留无表示父项与未闭合表面记录 |
| 吊锚 | 4 个锚体与墙的长轴共同跨度均为 200 mm。至最近配筋表面的三维距离约 19.45 至 25 mm。不能据此核定承载力 |
| 防水与穿板 | 自建米制 IFC 试件，以 80 mm 为人工测试值。识别 100 mm 搭接、40 mm 短搭接和 2 mm 断缝。2 组偏移管线命中洞口且穿入楼板。三组均需另核穿透处密封 |
| 故障图 | 21 份各删除一条长线并加入错位线。几何回读、单图打印采样和同版对照分别检出 21 份。正常图重打 21 份未误报 |
| 记录注错 | 主样本 21 × 30 次、专项 35 次共 665 次均拦截。这些是内存反例，另计于故障图 |

本版输出为复核资料。试验刀具库和防水案例是受控数据。现场防水、载荷、锚固设计和生产工艺不在本次测试范围内。部分机电构件缺失闭合实体，净距和碰撞结论仅覆盖明确记录的检查范围。EN、德国、英国建筑配置需核对项目选定版次。图面文字为英文。外部输入仅在本机使用，源项目版权及许可仍适用。未发布。

## English

AutoCAD 2024 produced 164 review sheets across 14 profiles and 21 screened external samples. The final plans were recomputed and compared against the same-source native drawings. There were 139 base sheets and 25 new decision and coordination sheets, plus 15 specialist sheets. Four coordinated or specialist IFCs supplement the main inputs. File hashes were compared with 9,058 earlier entries. This excludes exact duplicates only.

The run covered 78 bore segments, 122 assembly pairs and 23 local node views. One segment lacked axial entry. All 21 deliberate DWG substitutions were detected in geometry and on paper, with no alarms on 21 unchanged replots. All 665 separate in-memory negative controls were blocked. These controlled trials do not establish universal accuracy.

The tool list and three membrane models are synthetic regression inputs. The 80 mm lap is a test value. The reinforcement and ventilation surveys and three-discipline residential files use external IFC inputs. Seal performance, structural anchorage capacity, fixture clearance, project-specific standards and production approval remain outside the measured scope.

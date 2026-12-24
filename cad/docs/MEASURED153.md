# 1.5.3 本机复核 / Local evaluation

## 旧问题复测

原 17 组孔轴的两种计算间隙给出一致的最小径结论。14 组贯通，ISO-M H07、H08 仅从负向进入，EN-M H02 仅从正向进入。ISO-M H03 至 H06 大径段存在局部孔壁缺口，不能作为完整通孔交付。原 9 对重叠均有共同材料，分布在 14 个区域。气缸 2 对存在 0.35 mm 径向重叠，机器人支撑 5 对呈相似环形特征，摇杆 1 对为复杂轮廓，按钮 1 对含 6 个区域。没有推定过盈许可、螺纹或弹性形变。原件未改。另生成 8 张原生复核页。

## 新样本

AutoCAD 2024 测试覆盖中国、ISO、欧洲 EN、德国、英国、美国及日本的机械和建筑配置。7 件单件、7 套多实体装配和 7 套建筑资料各用一套对应配置。共 8 个仓库的 21 份不同文件，已与此前 6,681 条文件记录按大小和 SHA-256 排重。筛选经过几何与兼容性预检，不能排除同设计的其他导出版本。另有候选因视图差异、缺少轴孔证据或超时而停止，未纳入通过集合。每个配置的样本不同，本轮没有做 21 份输入与 14 个配置的全组合。图面示例为英文。

| 实测 | 结果 |
| --- | --- |
| 139 张正式测试页 | 285 个视图，22,225 个视图图元，353 个原生尺寸，1,910,599 个可见线打印采样点 |
| 74 组孔轴 | 89 段柱面，85 次分径试验，72 组最小径贯通。日本热端夹座两组内部受阻 |
| 42 个实体 | 134 对，16 对存在共同材料，28 对接触候选。1 号与 10 号传感器支架组件重叠约 0.006848 mm³，整件求差与局部复算的差异已保留 |
| 5 份 IFC 和 2 份 DXF | 14 个代表节点，26 幅节点视图，另有 1 页五层墙推导剖面。10 个 IFC 节点中 6 个层厚总和与宿主跨度相符，3 个冲突，1 个缺少层表 |
| 物理故障图 | 21 张主图各删除一条长线并错位加入另一条，回读几何、单图采样和同版对照分别检出 21 张。21 张原图重打未误报 |
| 内存反例 | 每套 26 项，546 项均被拦截。它们并非独立 DWG。未检出错误的范围只涵盖指定试验 |

资料包保留输入出处及散列、可编辑 DWG、回读 DXF、PDF、节点及检查证据。修正脚本后，几何、标注、表格和来源均与新方案吻合的图页沿用已重开的原生文件，再次核对并记录 rechecked_existing。全部 139 页使用最终脚本从源输入重新计算 DXF 方案。独立包未包含第三方输入模型、标准全文或私有接口凭证。

工程边界包括非正交或不完整加工面、刀具路径与功能公差、配合与设计意图、项目指定节点、防水锚固及多专业审查。EN、德国、英国建筑配置仍需核实适用标准版次。仅供本机复核，未发布。

## English

Two guard sizes agreed on all 17 earlier axes. Fourteen admitted the smallest guarded diameter. Three admitted one side only. Four larger walls had local gaps. Nine earlier intersections contained material in 14 regions. Eight additional sheets document those findings. No production change was authorized.

The AutoCAD 2024 run used 21 screened inputs from eight repositories across 14 discipline and regional profiles. Hash screening excludes identical files. This was a selected test set, with separate inputs per profile. The 139 sheets include 285 views, 22,225 view entities and 353 native dimensions. The checks cover 74 axes, 134 assembly pairs, 14 representative junctions and one separate layer drawing. Six IFC detail stacks matched the host span, three conflicted and one was missing. Prior native sheets were reused only after comparing source and plan, then rechecking readback. The final CLI recomputed all 139 drawing plans.

All 21 controlled wrong DWGs were detected geometrically and on paper. None of the 21 unchanged replots raised alerts. All 546 separate in-memory faults were blocked. These trials cannot guarantee completeness for arbitrary geometry. Production tolerances, interference intent, interface detailing, waterproofing, fastening and approval remain project decisions.

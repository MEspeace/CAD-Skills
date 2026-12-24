# 阶梯剖与尺寸核对 · 1.5.7

先读对应的地区机械卡。CN-M、ISO-M、EN-M、DE-M、UK-M、US-M、JP-M 采用同一套几何检查。用项目协议明确单位、投影法、视向、切线和版次。规则卡不代替标准条款或工程批准。

## 剖切与保留实体

- 支持单实体与在同一坐标系中的多实体 STEP，当前覆盖 2 至 6 个平行直剖段。自动建议会考虑轴线、零件包围盒、构件分布和纸面比例。实际样本为三、四段。若切段落空、截到的装配实体不足两个、切面与端面重合或存在共同材料，暂停并给出原因。禁止偷偷换切位后声称原需求通过。
- 原模型坐标以毫米复核。axes 两个字母分别给定 U 正向和 N 向观察者的正轴，V = N × U。箭头向下，保留每一段的 V ≤ level 部分。剖视图纸面坐标为 U 和 −N。turns 为切换位置的绝对 U 值，必须严格递增，levels 比 turns 多一个。纸面路线表使用相对主视图最小值。不要将表内相对尺寸重新当绝对值输入。
- 对每段先对整套保留体做消隐，再按 U 范围截取。真实轮廓和填充分别裁剪，拼接不要加人工竖缝。相邻构件独立填充，保留实际接触界面，不能以填充边代替实线。
- 路线需按项目依据确定。先保存原始 route.json 作为外部输入。对来源不可信的图纸，不接受图面自带的路线表作为唯一依据。自动路线只能用于评审。图审还需检查螺栓、销、轴、肋等纵剖表达约定。通用多实体几何并不包含装配属性、采购名称或全部不剖规则。

## 独立验收

1. 读取实际 DWG 重开后的 DXF、表格文字块及图纸，解析剖切折线与箭头、图幅、投影和单位。用预存路线及原始 STEP 验证，不将生成器的路径清单当作三维真值。
2. 并行核对原生尺寸值、定义点、显示文字和打印输出。尺寸强制覆盖可留下旧显示缓存，即使打印差为零也要拦截。英寸按 25.4 mm 换算。见[加工尺寸与曲面核对](size157.md)。
3. 从原实体平面截交和材料分类计算截面，独立网格与深度裁剪检测三视图、切口和后方实边的遗漏及多画。细节见[验收算法](oracle157.md)。数值阈值 0.025 mm 是软件检测阈值。对细于阈值的结构和近光顺过渡不可推断零漏线。
4. 发生疑点时对全模型原生边、邻面法向和逐条射线复查。probe 仅为阶梯剖的后方原生边和环面支撑轮廓提供候选。occlusion 对普通正投影候选边做遮挡复判，把有近侧面遮挡的区间送入隐藏线。二者均须使用新目录，再走完整独立验收。不得抄录缺口坐标补线或放宽公差。没有明确几何证据时保留 HOLD。
5. 未覆盖回转剖、曲折剖任意转轴、自由布图、所有隐线和标注的逐像素证明。完整加工要求、材料、基准体系、螺纹、公差、粗糙度、热处理、装夹和功能配合等以经批准的资料为准。输出只到复核。

## Offset sections and independent review

Use one of the seven mechanical profiles and confirm drawing units, projection, source revision and the actual cutting path. The supported plan uses two to six parallel stations. The first axis is U, the second is N, and V = N × U. Retain V ≤ level for each leg. Hide geometry against the complete retained assembly before clipping in U. Never invent a vertical edge just to close a hatch cell.

Recheck the saved native drawing against the original solid and the independently preserved route. Audit all three visible orthographic outlines, cut edges, exposed rear geometry, hatch regions, dimensions, unit conversion and regenerated table cells. A matching PDF alone cannot establish that the native measurement is correct. Stop on uncertain geometry. Machine-specific requirements and production approval remain outside this geometric review.

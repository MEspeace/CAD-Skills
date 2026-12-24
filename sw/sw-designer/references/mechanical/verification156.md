# 原生工程图独立校核 · 1.5.6-local

用户需要机械零件或工程图时，先把批准依据和结构意图写为独立输入。记录来源、配置、版次、单位、前视基准、投影、孔组、切向、剖切位置和尺寸链。核对实际模型与图面时不得用出图程序返回的图元列表作为唯一真值。

## 绘图及改参

- 尺寸按模型、特征或草图、参数名、所属视图及引用配置识别。导入原生标注，保留模型引用，按孔径、深度、定位、总体尺寸分区排布。同数值不能说明两个尺寸重复。仅在同一参数重复或已核实方程等价时隐藏重复项。保留其余独立约束。不能用改文字冒充改尺寸。
- 每一个孔心都要有与投影相符的中心标记。均布孔组可以用径向标记和公用节圆。检查实际交叉笔画和节圆经过各孔心，不能只统计一个图块。数量、孔径、沉孔直径和深度应能分别识别。
- 由实际剖切箭头确定观察方向。沿主视图向下观察、水平向右为 +X 时，剖视图竖直向上为 −Z。单独计算截面材料和后半实体可见边。全剖必须包含后方可见轮廓。仅显示材料的断面需要另外标识，不能代替全剖。
- 改孔距后重新读取剖切线位置和模型。若设计意图为剖过某一孔排，按同一基准重新确定孔排位置。本轮转接板选择上排安装孔，切线 Y 等于纵向孔距的一半。基准、方向、孔排或结构不明确时停止自动改线。
- 使用公制源值或以十进制 25.4 精确换算的英制源值，API 长度以米传递。按配置读取模型参数，并单独核对图样单位、每个标注的单位覆盖和最终显示。美标示例以四位小数显示英寸，其余样例以两位小数显示毫米。这是本轮显示精度，未指定制造公差。

## 验收与停止条件

1. 保存、关闭、重开。搬移图模副本后以新进程先开图纸，检查引用路径、配置和重建结果。原生尺寸取实际显示文本，区分数量前缀、直径符号与数值。还要比对导出的 DXF 测量值和文字。关联参数相同仍需核对显示文字。
2. 从独立需求重建参照实体，与实际导出 STEP 双向相减。按预定视向投影，检查位置和视图矩阵。剖视用半空间裁切后再消隐。另以切平面求交核对填充边界。检查少线、多线和同数量错位，不能只看图元数或总体积。
3. 对原生视图导出图层、中心标记、剖切符号、尺寸引线与打印结果分别复验。必要时将原图和故障副本分开测试。遇到悬空、隐藏、错位、重复、方向冲突、材料填充失配、过期文字、打印丢线或证据不足时停止交付，保留失败样本。
4. 结果至多为 REVIEW。完整加工图另核功能基准、工艺、几何公差、材料、粗糙度和客户要求。示例程序只验证指定几何和配置，不能把阈值或地区预设当作生产批准。

## Independent drawing review

Start from authorized dimensions and intent. Make a separate geometric witness, check STEP volume differences both ways, project it independently, clip the retained half for a full section, and check the hatch against a plane intersection. Validate arrows, projected background, units, center strokes, dimension references, quantity prefixes and displayed values after reopening. A comparison with the generator's own list cannot be the only gate. Keep manufacturing decisions and sign-off pending until supported by project data.

The local 1.5.6 workflow covers a controlled set of native parametric parts in SOLIDWORKS 2025. It does not justify unattended production use or generalize to arbitrary topology changes.

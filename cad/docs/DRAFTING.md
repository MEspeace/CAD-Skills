# 1.5.0 本地出图试验 / Local drafting trials

[新图规划](../cad-plan-2d/references/drafting.md) · [命令、输入和约束 / Commands and limits](../cad-draw-2d/references/drafting.md)

## 测试范围

七种机械配置各一份 STEP，七种建筑配置合计四份 IFC、三份 DXF。14 份源文件来自七个仓库，按文件 SHA-256 对照本地前几轮 3,928 个文件条目。内容去重不能证明设计之间互相独立。试验按格式、可解析性及可用几何筛选，开发和验证共用这些文件。样本包括机械臂连杆、夹爪齿轮、双件导轨支架、24 实体三通管夹、庄园、教室和带楼梯的湖畔餐厅。复杂度和制图习惯不代表相应地区。

在 Windows 与 AutoCAD 2024 Core Console 上，分别生成并重开 26 张 A3 新图，核对 79 个视图、14,239 个视图图元、104 个原生尺寸与 696 个文字、尺寸或表格外框。5,528 个视图图元为隐线段。表格以整体外框统计。没有观察到所检查的轮廓遗漏、额外图元、尺寸显示差异或外框冲突。实线印迹共采样 642,348 点。另有 14 张故障图和三张从零创建的样图，均不计入前述统计。

- 机械部分采用正交消隐与细分精度不同的第二条曲线提取路径。主投影按实体截切抽查 570 个边界点。截面核对面积和截交线。机械臂连杆无序拼环漏区，改用拓扑顺序后得到 1,116.5114 mm²，实体求交为 1,116.4752 mm²。两个路径共用 OCCT，切片抽查无法排除所有内轮廓遗漏。
- 三向内圆柱候选共 43 条。尺寸、坐标表和跨度均来自几何。完整功能尺寸链、斜孔、基准、工艺、螺纹和公差尚需设计资料。两个多实体模型共 26 个实体，已关联分件编号和明细索引，未还原采购 BOM。
- 建筑按楼层、切点、原始投影范围和细部位置绘制。模型端比较实体及网格交线。二维输入逐图元检查已识别的平面几何，原文字、尺寸和填充不在重绘范围。没有推断原设计的完整轴网或整套施工图。
- 每种配置删除主轮廓再放入一条偏移副线，保持数量不变。逐一配对拦截 14/14。第一轮印迹检查检出 13/14，邻近墨迹遮蔽了一处缺口。缩小到一个相邻像素复验后，正常图 26/26 通过，故障图 14/14 检出。另外 112 次内存反例覆盖缺线、重线、关闭图层、禁止打印、英寸与毫米混用、尺寸改写、表格改写及辅助线缺失。印迹采样与路径回读互补。工程复核仍然必要。
- 另用 [从零样例](../examples/blank150.py) 生成有台阶沉孔的夹具板及含门窗、楼梯的平面图。已在 CN-M 和 CN-A 各运行一次原生流程。基础草图任务继续由 cad.py 处理。

## English

Fourteen selected inputs from seven repositories produced 26 A3 drawings with 79 views, 14,239 view entities, 104 native dimensions and 642,348 plotted visible samples. Matching used source geometry, multiplicity, drawing layers and plotted evidence. STEP projections shared OCCT and were supplemented by 570 sectional boundary samples. Two multibody models used a 26-body index. The 43 axial candidates describe geometry. Functional datums and a complete manufacturing dimension scheme require design authority. Architectural scope is limited to selected cuts, plan layers and indexed details.

Each equal-count missing-and-extra test was caught by geometric validation. The initial plot check missed one of 14 defects. With a one-pixel search, all 14 were caught and all 26 controls passed on the same fixtures. There were 112 additional in-memory checks. The two independent blank designs produced three further pages. Results are local software checks on a selected development set and do not certify production use.

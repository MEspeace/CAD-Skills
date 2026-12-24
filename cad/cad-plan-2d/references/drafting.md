# 1.5.0 新图规划 / New drawing plan

先确认输入类型、尺寸来源和版次。基于文字及草图的二维任务使用原有任务格式。需要立体投影时使用可验证 STEP 实体或 IFC，已有建筑平面可用可读的毫米或英寸 DXF。不得从标题语言、文件名或常见用途猜定单位、投影法、楼层或加工公差。

1. 机械单件计算三个主方向的内圆柱面与投影面积，选择主视方向。给出第一角或第三角、俯视和右视对正关系。区分可见棱线、轮廓、不可见轮廓、剖切面和填充。未指定的切法属于建议。复杂阶梯与旋转剖另见[高级流程](advanced.md)。
2. 将外廓和形体实测尺寸与功能要求分开。自动选择基线位置与部分孔中心定位。列出孔轴、柱面直径、轴向跨度、关联面。螺纹、配合、粗糙度、深度定义、几何公差和功能基准均须另有明确依据。原点只用作坐标读数。
3. 多实体 STEP 先进行整体消隐，再给每个源实体单独编号和引线。跨页核对数量及目标。缺少产品结构和批准物料清单时仅交付实体索引。
4. 建筑 IFC 记录楼层、切高、竖直剖面位置、所切构件和独立求交结果。标明选定位置或自动建议的区别。来源 DXF 没有足够高度信息时只画平面和详图。外廓轴标不能冒充原设计轴网。
5. 预留尺寸、文字和明细表区域，实际打印后核对可见轮廓。缺少可靠几何或文字干涉时阻止交付，保留失败报告。最终图仍须工程复核。

## English

Separate input dimensions from engineering intent. For STEP, rank principal views, align orthographic views and select an evidenced material section. Keep coordinate origins distinct from functional datums. Confirm thread, fit, finish, tolerances and depth semantics independently. Use whole-assembly occlusion plus a body index when the product hierarchy is unavailable. For buildings, log levels and cutting planes. Do not extrapolate heights from isolated plans. Reserve annotation space, inspect reopened geometry, and check the physical plot. Report pending evidence and approval requirements.

# 阶梯剖视与曲面独立验收 · 1.5.7

本页用于单实体、装配体正投影及平行剖切平面的阶梯剖。由图纸回读端识别视向、箭头、折点、比例和单位，提供最终可见线和真实填充环。几何验收端只接收原始 STEP 与这些读数，不读取出图器的消隐结果、预期线表或理想填充。其他规则参见[机械单件验收](review156.md)。

## 几何约定

- 使用模型毫米。右手正交基的三行依次为 U、V、N，U × V = N。正投影从 +N 看向 −N，图面为 U、V。必须核对画法和图面布置，不能通过反射、补偿旋转或重新拟合图纸消除方向错误。
- 阶梯剖的每一行是 [U 起点, U 终点, V 切位]。沿 U 严格递增，各段相接，首末段应伸至外包范围以外。当前验收方向由上向下，保留 V 不大于切位的部分，画面坐标为 U、−N。
- 分段从实体与剖切平面的交线构造闭合单元，并用立体内外判定选择材料。用真实的截线裁到各段 U 范围。闭合填充时补入的裁切窗竖边不能自动当作可见轮廓。真实物理边恰好落在折点时仍需保留。
- 同一实体各段填充合并后再核对。相邻实体接触面不能吞并，不得用相同外轮廓覆盖实体间应保留的接触边。用空间包围盒筛查干涉候选，再计算共同实体体积。几何相交、接触及设计允许性是不同结论。若出现超过 0.000001 mm³ 的共同材料，当前自动判据暂停，需取得装配设计依据。
- 各实体分别提取可见轮廓候选。组合所有保留体的表面三角形，按空间深度裁去遮挡区段。独立核对切口线、后方可见边、填充差、额外笔画。正投影单独核对可见线，尺寸、层、隐藏线和打印还需在图纸回读环节验证。

## 数值边界

默认线位核对阈值为 0.025 mm，网格目标挠度为该值的 1/16，剖面曲线目标挠度为 1/24。统计的是超出邻域后的未覆盖长度，不直接代表整条原生边的长度。这些数值只用于几何复核，不是加工公差。残差小于阈值不能证明更小的细节无缺失。近光顺分界线以 12° 为网格候选分类界限，必要时由设计者确认真实画法。

曲面三角片可能在接近切线处发生法向反折。正投影补充检查仅针对同一面的两邻接三角片共享的内部对角线。圆锥先检验轴向与半角能否产生视切。其余曲面在相邻三角片的参数重心和四分重心格点读取解析面法向。每片 16 次，全部稳定同向时剔除网格假边。遇到奇异点、不确定切向或不同实体边界保留候选，不通过扩大容差让结果过关。剖视中的后方几何仍按保守深度裁剪验收。

独立验收器不能从对称实体唯一推断真实剖切意图。若不同切位产生相同图形，仍须核对切位依据。超出平行阶梯剖的旋转展开、局部边界、未闭合曲面体、刻意过盈、非正交或证据不全的图样不得套用通过结论。

## 回归验证与未通过证据

- 合成 STEP 覆盖三段不同孔排、原生材料截线、沉孔后缘、转折伪线、装配公共边、多体遮挡、等面积球面反向、圆锥与环面。测试刻意删除真实轮廓并添加多余笔画。
- 5do1、pru77、Ult186 首次投影检查受网格假轮廓影响。原曲面法向核验后，原线稿与独立正投影双向残差均为 0 mm。分别删最长线和加离散伪线，六个内存反例均按缺线或多线拒绝。
- Ada184 的首轮候选按 U=Y、V=−X、N=Z，转折 U 为 −7.12 和 7.12 mm，三段切位为 −5、0、6.8 mm。后方未覆盖长度约 6.668 mm，集中于剖视屏幕竖坐标 0 的右侧。独立查询实体 0 的面 3 与面 12 的圆弧交界，65 个目标区域采样中 24 个未见遮挡。
- Ada254 的首轮候选按 U=Z、V=X、N=Y，转折 U 为 −26.2972 和 −11.2028 mm，三段切位为 −2.275、3.096、−2.2016 mm。后方未覆盖长度约 5.587 mm。实体 0 的面 3 与面 34 的平面和圆柱相交椭圆，在争议范围内 42 个采样中 41 个无遮挡。两件记录属于原始候选剖视，仅表明这两个图版需复查，不能当作已验收图纸，亦不能据此判断原 STEP 设计错误。面序号为本机读入后的零起点枚举。

## 后续复核与修复

上述两件初试失败保持记录。启用 `--probe` 从真实拓扑边与邻面法向建立候选，对整套装配做射线遮挡判断。环面在整体包络极值处另验完整切向轮廓。Ada254 的正视争议还涉及 B 样条周期面退化极点，只有在边界确实缩为一点、两圈各 16 个内侧解析法向收敛并且不跨真实拓扑边时才排除网格对角线。两件重新生成并重开后通过。再从两份 DWG 的试验副本移除补线，均按后方线缺失拒绝。

5do1 的另一处侧视多画问题来自 B 样条与环面交界。`--occlusion` 从候选三维边自身深度向观察者检查，前面有遮挡的区间改入虚线。程序以独立可见性核查重新验收。数值采样不能证明任意微小边线完整。图层虚线还须做文件、对象和打印侧核对。

## English · Independent stepped section acceptance

Accept a right-handed frame with rows U, V, N and model millimetres. The ordinary view looks from +N onto U, V. For downward arrows, keep V ≤ each station and display U, −N. Supply contiguous parallel strips covering the entire part. Clip physical edges before closing the hatch cells. Never add a divider solely because a cutter steps. Keep contact boundaries between separate solids. Check interference independently before evaluating visibility.

The witness classifies original STEP intersections and independently clips triangulated visible edges against the depth of every retained body. Compare both missing and extra ink. Each internal mesh diagonal flagged as a possible spurious contour requires local differential evidence before exclusion in the ordinary view. A missing rear edge in a section is not resolved by matching the hatch area. Unsupported geometry, uncertain orientation and conflicting material remain on hold. Numerical thresholds are for review and do not establish manufacturing tolerances or approval.

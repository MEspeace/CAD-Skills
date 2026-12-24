# 原生圆形局部放大图 · 1.5.8

1. 按[单件重建](reconstruction157.md)和[原生图模复验](verification156.md)确认源文件摘要、单位、投影、有效单实体与支持面。只接受能由线弧、等深拉伸和贯通切除重建的单件，至少两个圆孔。示例按直径归组、首组孔径上调 0.10 mm、板厚上调 15%，用于联动测试。没有授权时勿把试验值写入用户原件或生产图。
2. 在纸面坐标下按孔群和轮廓密度选取围绕非种子孔的放大区域。为母圈、B 标记、A-A 剖切箭头和直径引线分别留空。依据选中的孔排剖切，保留全剖的后方可见线。无可靠布置时停留待核。薄板需要单独检查厚度方向可读性。
3. 在母视图草图建立圆，以 SolidWorks 原生局部视图显示该区域。保留模型关联、B 索引、放大比例和尺寸引线。重开、改参及回退后分别检查母圈对应位置和半径、B 字框与边线、引线对所引用孔的落点、引线交叉和剖切箭头。避免用桥接线、覆盖或隐藏标注消除冲突。
4. 根据原始 STEP 和批准的改动独立重建参照，沿视向用圆柱与参照求交，再消隐投影。按子图位置单独与 DXF 比对缺边、多边和重复线，核实打印印迹。母图不能代替子图验收。联动仅覆盖厚度和首孔组直径，不承诺跟随孔位变动、任意拓扑或批量装配变更。
5. 本机 MechanicalStudio 入口为 sw/v158/Run158.ps1。需完整项目、SolidWorks 2025、本地 Interop、Python 和 Poppler。由本地脚本生成，出图后执行程序校核和 AI 独立复审。原生局部放大 B 与 A-A 全剖分别表达细节和内部结构，本流程未自动创建局部破断剖。

## Native detail views

Prove the source is a single straight extrusion. Choose a circular detail from grouped bores, keep the parent callout off contours, and place diameter leaders around the index and cutting arrows. Reopen the drawing and verify each state against the source solid clipped by the detail cylinder. Compare the local projection in its own view coordinates. This feature supports controlled changes to thickness and the first bore group. This workflow generates a circular detail. Broken-out sections use a separate workflow.

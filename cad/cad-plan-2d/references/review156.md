# 机械零件图独立验收 · 1.5.6

适用于 CN-M、ISO-M、EN-M、DE-M、UK-M、US-M、JP-M。与对应的地区规则卡同时使用。此处是程序的验收约定。用户合同、受控图样、适用标准条款及批准版次仍需核对。自动流程只支持单实体、直切面及指定的布局。

## 先约定验收依据

1. 从原始 STEP、已确认尺寸及项目要求建立独立输入。记录文件摘要、版次、图幅、投影法、单位、主视方向、功能基准、剖切位置与箭头。不得只从草图、绘图清单或同一程序导出的理想线表验收。
2. 首角或第三角必须按项目给定。当前约定 U 向右、V 向上、N 朝主视观察者，U × V = N。箭头朝下时，视线为 −V，保留 V 坐标不大于切面坐标的实体。剖视屏幕坐标为 U、−N。上下翻转不得用镜像对齐消除。其他切向必须先另行求基并验证。
3. 断面只说明切口形状。全剖视图还要有切平面后方无遮挡的可见线，包括孔口、台阶、出口和轮廓。检查因剖切而消失的轮廓也未被错误添回。剖面填充边界必须独立于实线验收。斜交椭圆先取真实三维可见边再采样。不要通过放宽公差掩盖丢线。
4. 同轴孔段合并一道中心标识。正对观察者的完整圆柱特征在主视图逐中心核对横、纵两线，侧向投影核实轴段，剖切位正穿孔轴时再核剖视中心。未覆盖偏斜孔、局部弧或非完整柱面时列为待核。
5. 区分尺寸表、屏幕显示和底层驱动。结合外形尺寸、同排孔距、孔位、直径、数量、分段长度、轴向起止位置及板厚。核对原生尺寸定义点、实际值、直径符号、精度和显示文字。英制精确按 25.4 mm/in 转换。核对孔段长度与进刀深度的区别，不按示意圆柱推断通孔、螺纹或刀具深度。
6. 先重开 DWG 并回读，再做独立 STEP 交线、实体内外分类、后方轮廓及遮挡计算，并检查图纸打印。独立验收器不导入出图器的截交或消隐程序。最后另做文件传递校核。实际图面与出图计划相符只证明传递无差异。
7. 图纸必须经删线、保数量错移、填充和实线同步错移、反箭头、缺中心、改尺寸等反例抽测。失败标 HOLD，不能静默回退至旧流程。无原生回读的文件仅作 DRAFT_ONLY。全部通过仍为 NATIVE_REVIEW。不得自动发布或当作生产批准。

## 可重复的基准件

BridgeCN_B 的板厚 18 mm，板下排两孔中心为 (±64, −37)，沉孔直径 18，深 6，通孔直径 10。下排向下全剖，在每个孔的截面上表面、沉台和下表面分别保留 18、10、10 mm 三段可见线，两侧合计 76 mm。填充净面积 2424 mm²。Ø66 凸台在已移除的一侧，不能画回。更换切面后从零重算，禁止套用此例的数值。

## Independent acceptance of mechanical sections

Use the selected regional card and the approved project revision. Record the original STEP, dimensions, projection convention and cut direction before drafting. For the supported downward cut, the retained half has V ≤ cut and the image basis is U, −N. A section view includes visible geometry beyond the cut. Verify hatch and outlines separately. Do not accept a mirrored registration. Resolve the visible 3D curve intervals before flattening.

Read back native geometry, dimensions, actual text and print output. Verify centres, hole spacing, cylinder diameters and spans, coordinates and true section size independently of the drawing recipe. Compare with a plane intersection, solid classification and a separately depth-clipped mesh. Test missing, extra and displaced edges, coordinated line and hatch faults, missing centre lines, a reversed arrow and stale dimensions. Fail closed if the checks cannot be completed. This procedure covers a known sheet layout with a single solid and one straight cut. It does not authorize production.

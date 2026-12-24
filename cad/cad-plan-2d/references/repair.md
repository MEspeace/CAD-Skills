# 三维参照和受管线修复 / 3D references and managed line repair

## 先登记依据

- 确定当前获准使用的模型、图纸版次和设计目的。模型文件散列标识内容，不能代替审批。图纸可能更新过，依据冲突时列出两侧证据并暂停修改。
- 登记物理单位、世界坐标、视向和剖切路径。IFC 指定水平、竖向剖切坐标和构件类别。位置均用世界毫米。图纸的输出单位单独记录，英寸按 25.4 mm 折算一次。不得用任意缩放、挪动切面或删除不匹配构件消除差异。
- 先用模型推导预期线，再对图纸双向比对。STEP 单实体视图共用 OCCT 和剖切路径，剖面的生成与复核用不同布尔构造。IFC 用三角网格截交出图，重新读取模型并从 B-rep 求交核查。两条路径共享 IFC 解析、几何内核和构件选择。参照独立于待验图线，仍可能存在共同错误。
- 只在两层均由程序独占、没有手工线且被明确授权时修复。MC-PRIMARY 是第一视图，MC-SECTION 是第二视图。人画的线、注记、填充和尺寸放在独立图层。原始散图、图层混用、模型版次不明、切面不明、设计变更和大范围偏移都应先核查。禁止把已有客户图简单改层名后套用。
- 直线缺失和多余独立直线可尝试在新目录修复。曲线、带属性的线、同位重复、局部重合、断裂符号、门扇开启符号、控制线和文字表达不能靠此检查确认。机械匹配距离 0.01 mm，建筑 0.05 mm，都是软件阈值。细小差异可能被忽略。门窗洞口不得靠闭合轮廓猜补。复核仍有疑点则保留原图和坐标。
- 原样例 studio_building 另用实体墙、洞口、屋面和窗构建参照，检验墙身平剖与指定东立面。仅适用于该样例。实际 IFC 入口检验指定切面内的构件截交线，不能据此宣称完整立面、通用建筑符号或全部视图已验。

## Evidence before edits

Record the approved model, drawing revision, physical units, view direction and section route. A content hash cannot establish design authority. Where revisions or evidence conflict, present both sides and hold. Do not move planes or omit elements to make differences disappear. Store model-space offsets and cut levels in millimetres. Convert inch drawings once at 25.4 mm/in.

Generate the STEP section and its check using different boolean constructions on the same OCCT kernel and route. IFC drawing uses triangle sections. Recheck a fresh B-rep section from the IFC model. The IFC loader, geometry engine and type selection remain shared dependencies. A model witness is independent of the drawing entities but cannot exclude common errors.

Only explicitly authorized, exclusively generated MC-PRIMARY and MC-SECTION layers qualify for edits. Keep user lines, notes, dimensions and hatches separate. Unknown provenance, mixed layers, uncertain revisions and unconfirmed cuts require review. Never relabel customer drawings to enable repair. Only plain straight gaps and isolated surplus lines are eligible. Check distances of 0.01 mm for STEP and 0.05 mm for IFC are software tolerances. Coincident duplicates, smaller gaps, curves, symbolic breaks, swings, text and design intent require additional checks. The studio_building fixture checks its wall section and selected east elevation edges only. Real IFC tests cover intersections of the selected types, not complete architectural views.

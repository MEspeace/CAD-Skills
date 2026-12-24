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

## 执行 / Commands

在源码包根目录执行，使用 Python 3.12 x64。单独安装技能时将脚本路径改到该技能的 scripts 目录。使用本地测试包里的 view.json 复跑时按 sources.json 取相同散列的模型。每次选择新输出目录。

Run from the extracted source root with Python 3.12 x64. For a separately installed skill, use its scripts directory. To replay local cases, use the matching model hash in sources.json and the corresponding view.json. Always choose a fresh output directory.

~~~powershell
python tools/setup_env.py --ifc
$py = (Resolve-Path .\.venv\Scripts\python.exe).Path
& $py tools/doctor.py ifc
& $py cad-draw-2d/scripts/registered.py model.ifc --job job.json --out new-plan
& $py cad-draw-2d/scripts/repair_views.py model.ifc input.dxf --view new-plan/view.json --out check
& $py cad-draw-2d/scripts/repair_views.py model.ifc input.dxf --view new-plan/view.json --repair-managed --out candidate
~~~

以下为 IFC 登记格式示例。项目中切高、坐标和类别由图纸依据决定。axis 的 0、1、2 分别指 X、Y、Z，先水平后竖直。STEP 路径采用 kind 为 step、profile 为机械卡，route 包含 kind、正交 axes 和 path。已有 view.json 可直接作为同一版模型的 job.json 复跑，生成时按 A3 重新布局。复核必须使用与被验图绑定的原 view.json。

The IFC example uses X, Y and Z axis indices 0, 1 and 2. Select levels and types from project evidence. A STEP job uses kind step, a mechanical profile and a route with kind, orthogonal axes and path. A saved view.json can be reused as a job for a freshly laid out A3 sheet. Recheck against the registration belonging to the drawing being inspected.

~~~json
{"kind":"ifc","profile":"CN-A","planes":[
  {"axis":2,"level_mm":1200,"types":["IfcWall","IfcColumn","IfcDoor","IfcWindow"]},
  {"axis":1,"level_mm":3622.8,"types":["IfcWall","IfcColumn","IfcDoor","IfcWindow","IfcBeam","IfcSlab","IfcRoof","IfcStairFlight"]}
]}
~~~

~~~json
{"kind":"step","profile":"DE-M","route":{"kind":"full","axes":[[0,1,0],[-1,0,0],[0,0,1]],"path":[[-30.36,5.376],[24.36,5.376]]}}
~~~

仅在 Windows 和 AutoCAD 2024 上使用原生桥。只使用可信的本地桥接代码及受支持的自生成图，禁止把不受信任的二进制作为桥。此通道经 DXF 回转，不支持任意第三方图纸、代理对象、外部参照或复杂布局。下例演示独立受管图，输入需与登记信息对应。

Native bridge for Windows with AutoCAD 2024. Use a trusted local bridge and supported generated sheets only. The DXF round trip does not support arbitrary third-party DWGs, proxy objects, xrefs or complex layouts. Supply the corresponding registration.

~~~powershell
.\cad-draw-2d\native\build.ps1
& $py cad-draw-2d/scripts/registered.py model.step --job route.json --out new-part --dwg
& $py cad-draw-2d/scripts/repair_dwg.py model.step input.dwg --view new-part/view.json --out dwg-review --repair-managed
~~~

默认只读。省略 --repair-managed 即可查看差异建议。查看 drawing-review.json 或 review.json。退出 1 和 HOLD 均拦截交付，失败目录内的候选文件只供诊断。退出 2 为评审状态。MATCHED_SCOPE 只涵盖已登记的范围，REPAIRED_REVIEW 为已修复待复核。DWG 在 repaired 中重开，检查生成范围、尺寸读数与文字、受保护图元的指定字段。切换标准前另核规则卡和版次，不自动签发。

Read-only by default. Omit --repair-managed for proposals only. Read drawing-review.json or review.json. Exit 1 or HOLD blocks delivery, including any intermediate files. Exit 2 indicates a review result. MATCHED_SCOPE concerns only registered geometry. REPAIRED_REVIEW is a candidate for review. The DWG command reopens repaired output and checks scoped geometry, dimensions and selected properties of protected objects. Validate the regional card and applicable edition separately.

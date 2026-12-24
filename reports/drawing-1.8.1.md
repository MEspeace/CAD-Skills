# CAD Skills 1.8.1 本机实测 · 多布局机械出图与故障册

本轮新建了双耳支架和滚轮总成，另取 8 件外来 STEP 进入最终图册。7 个机械地区配置合计 10 组，每组含基准、双错与方向反转对照，30 张图均实存 AutoCAD 2024 原生 DWG，再由独立进程重开、回读 DXF 和原生尺寸、打印 PDF。另存早期异常及版次冲突 12 张，显式相切线研究图 1 张，共生成 43 张原生图。这里统计出图和回读，审图检出率由独立引擎统计。

本地试验目录为 runs/1.9.0/draw。1.9.0 是开发目录代号，交付版本为 1.8.1。目录中的 Drawing-1.8.1-review.pdf 为 31 页本机图册，首页有 30 个跳转链接。variants.csv 记录 42 张基准、故障、对照和压力样本，selection.json 给出分组，proofs.json 保存主试验和压力试验的来源、显示净距、墨迹统计和注入记录。EN-comparison.pdf 是另行完成的三页相切线对照。

## 设计和数据来源

用 3,525 份此前工作区 STEP 文件的大小索引排除旧候选。新取 81 个不同内容哈希的公开 STEP，保留来源提交、大小和 SHA-256。未据此判断去掉命名或重新导出后的几何是否重复。下表列最终图册中的基准 ID、双错图 ID、几何与文本注入。反向对照只翻转一段路径，保留其几何。

| 配置及项目 | 来源 | 实体 | 基准 / 双错 | 双错图的变更 |
|---|---|---:|---|---|
| CN-M 型材直角接头 | [FreeCAD](https://github.com/FreeCAD/FreeCAD-library/blob/abe9eaf5243196137c68b25dda740b30dae6a423/Mechanical%20Parts/Profiles%20EN/Generic/T-slot_20x20_90_joint.step) | 1 | 88EE713A3 / C94B37E2B | 删除主视边，改图号 |
| ISO-M 链轮 | [FreeCAD](https://github.com/FreeCAD/FreeCAD-library/blob/abe9eaf5243196137c68b25dda740b30dae6a423/Mechanical%20Parts/Chains/Sprocket/ISO%20606/Simplex%20%C2%BCx%E2%85%9B%20z16.step) | 1 | 39E771088 / 8DAFF3260 | 缩短线段 0.183 mm，改图号 |
| EN-M 斜置端子 | [KiCad](https://github.com/KiCad/kicad-packages3D/blob/b8b3cfdfad88ba66f21002b3de51dc6f7d55ba5a/TerminalBlock_Altech.3dshapes/Altech_AK300_1x06_P5.00mm_45-Degree.step) | 1 | C5E5995A2 / 09571E5B9 | 重描俯视边，改名称 |
| DE-M 双件限位片 | [VoronUsers](https://github.com/VORONDesign/VoronUsers/blob/8e5067f4f6457da8a552983dd210ec48c40be2ca/orphaned_mods/edwardyeeks/Decontaminator_Purge_Bucket_%26_Nozzle_Scrubber/Legacy_Revisions/Rev1%2B2/CAD/individual_sheetstop_v2.2_v2.4_rev1%2B2.stp) | 2 | 1BE71C0D4 / FAE3BEFC1 | 删除隐线，覆写尺寸 |
| UK-M 风道壳体 | [VoronUsers](https://github.com/VORONDesign/VoronUsers/blob/8e5067f4f6457da8a552983dd210ec48c40be2ca/printer_mods/maximilian-foerg/AB_Turbo_Mod/CAD/AB_Turbo_Mod.step) | 1 | E9EDAFC72 / 4B09D0426 | 删除右视边，覆写尺寸 |
| US-M 驱动板 | [Adafruit](https://github.com/adafruit/Adafruit_CAD_Parts/blob/0be074c1c4855bdb660f1d18809d5897756d6f3c/1438%20Adafruit%20MotorShield/1438%20Adafruit%20MotorShield.step) | 9 | D90154D8E / 9674BB546 | 增加斜线，覆写尺寸 |
| JP-M 链条锚座 | [VoronUsers](https://github.com/VORONDesign/VoronUsers/blob/8e5067f4f6457da8a552983dd210ec48c40be2ca/legacy_printers/printer_mods/bryansj/Befenybay_Chain_Anchors/10x11_Befenybay_Chain_Top_Anchor.stp) | 2 | 0484CA931 / 310E0C551 | 平移右视边，改版次 |
| CN-M 电气面板 | [Rat Rig](https://github.com/Rat-Rig/V-Core-3/blob/4f5d91f42c9a9f7ec346c73728fa6329491aad8c/cad/panels/STEP/Imperial%20Units%20%28Inches%29/400/panel_electronics_split_400_plain_top_left.step) | 1 | 2ECA540EA / 4630990B7 | 平移主视边，覆写尺寸 |
| CN-M 双耳支架 | 本地建模 NEW01 | 1 | 4C8332EA0 / E79022A66 | 平移主视边，覆写尺寸 |
| ISO-M 滚轮总成 | 本地建模 NEW02 | 5 | CDD448015 / C5996992E | 重描主视边，改图号 |

[本地建模](../tools/draw190build.py)以独立几何操作清单生成支架、轮轴、六孔滚轮和两只间隔环。支架有竖直沉孔、横轴孔、两条长圆槽和中心孔。两份 STEP 保存后重开，39 面和 63 面，逐件体积均与建模前序列对账，总成 10 对实体布尔交集体积均在数值噪声范围内。该验证只涉及 STEP 几何和所设零件位置，不证明原生装配约束或实际生产配合。

## 出图与打印核对

[出图脚本](../tools/draw190.py)采用两种纸幅、第一角与第三角独立布置、原生毫米和英寸、多个非等宽区域，以及独立滚转的等轴测。两组测试采用无语义图层名。视图矩阵按右向、上向、法向三行登记，滚转已计入矩阵，不得再次旋转。纸面位置由原生坐标乘单位折算再除以比例因子得到。美国图按项目指定公制纸幅，原生坐标仍为英寸，原生尺寸保留 4 位精度。电气面板则读取真实英寸 STEP 后转毫米出图。

[原生批处理](../tools/draw190native.py)将注入操作与基准、等价对照分别落盘。每次在全新工程副本内运行，保存、关闭、重开后再次核验原生句柄、数值、覆写、可见路径与变更记录，真值保存在独立目录。另一路 Claude Code 指定 claude-opus-5-6 和 max 对照测试设计，模型回执核实成功。采纳了方向反转、原生单位和测量、显示文字分离、按原始操作核对结果等建议。该轮模型回执普通输入 2、缓存写入 1,595、缓存读取 2,751、输出 9,737，含思考 9,151。

[打印检查](../tools/draw190proof.py)核对最终 30 张图共 37,662 个原生图元、90 个原生尺寸和 510 个文字及标注框。未发现文字框互相压叠，实测文字框到模型笔画的最小距离 6.064 mm，尺寸文字到自身界线的最小横向或纵向净距为 3.8557 mm。打印页长边 3,600 像素，沿可见笔画每隔不超过纸面 0.45 mm 取样，187,639 个样本在半径两像素的方形邻域内均有墨迹。这只能验证 DWG 已有笔画在 PDF 上出现，无法证明与模型相比没有遗漏，亦不能检测完全重合的重复笔画。小于纸面 0.15 mm 的可见笔画仍有 5,307 项，包含曲线碎段、微小接缝和短轮廓。纸张打印机、线宽重叠和工艺图完整性未验证。

## 真实故障及额外对照

- **UK 风道。** 373 个面含 121 个 B 样条面。旧图 7227103D3 出现越过图框的长斜线，源自 OCC 俯视的一条 537 点轮廓曲线。端点在界内，中间点却远至模型坐标 16,261 mm。分裂后影响 5A8 至 5AE。修正后的[出图投影](../cad/cad-draw-2d/scripts/draw190paths.py)同时检查整条投影在三维包围盒投影内的范围。发生超界时，以模型中心为基点，在内存等比放大 10 倍，再提取轮廓并作逆变换。原始文件不变，不截断原曲线充当修复。新图 E9EDAFC72 重开后没有超界。旧图三张保留为压力测试，剔除出正常对照。
- **JP 锚座及 CN 薄板。** 分区审图指出旧图 8A2CD8361 的 10.45 与界线相交。原生字框宽 11.508 mm，文字两端越界各约 0.529 mm。762 dpi PDF 已确认。逐项追扫找到旧面板厚度 4 也碰线。复验时两张均选 A2，调整比例，对短尺寸外置文字，锚座与面板最小文字界线净距分别变为 4.6963 与 10.2896 mm。保留原 6 张作压力对照。
- **EN 端子。** C5E5995A2 的 P1T10 图块出现两枚孤立笔画。坐标映射到 6A4、694，分别来自 4 条可见 B 样条锐接缝。两个小圆角端点之间只有两条切向边 Rg1Line 6 和 14，各约 148.117 像素。因此属于省略相切线后的可读性风险，未确认丢失锐边。另出[显式相切线副本](../tools/draw190tangent.py)，在轴测图新添 34 个可见相切笔画及单独说明，重开确认原视图图元坐标和 3 个原生尺寸显示值均未改变。两图收入[同尺度比较册](../tools/draw190compare.py)。此选择应按任务确认，不能据孤立笔画直接连线。
- **原模型存在冲突。** [Ultimaker 2242](https://github.com/Ultimaker/Ultimaker3/blob/c417f37bb34a8bfd0dc6b1fc28b0b381417ce9cb/2242/2242-A/2242-A.step) 的路径为 2242-A，文件头与产品标识为 2242-B。使用另行布置的 31.7° 旋转投影测试，三张均保留为版次和几何压力例，未计为普通图。
- **图号及范围。** 两个独立项目共享局部图号 MD-108，禁止单独按图号合并。旧试验页中个别单实体英文计数沿用复数，现已调整生成逻辑，未覆写保留的原图。所有出图属于几何验证页，只有三条外廓定位尺寸，未补猜完整加工尺寸、公差、材料、图章或生产要求。

## 复验条件

上述脚本需要本机 CAD 环境和已收集的源文件。先构建 CadReview14.dll 至测试目录 bin，设置 PYTHONPATH 包含本项目 tools 和 cad/cad-draw-2d/scripts。调用 draw190build.py 新建 NEW01 和 NEW02，然后向 draw190.py 传根目录及案例索引，再向 draw190native.py 传目录和索引/阶段组合。阶段 0 为基准、1 为双错、2 为反向对照。索引 0、5、3、4、12、1、13、14、7、8 依次对应上表。draw190proof.py 读取已完成案例，draw190book.py 使用 pypdf 与 reportlab 导出本次图册。旧版压力例反映修正前状态，应从保留副本追溯。本地包和验证图不对外发布。

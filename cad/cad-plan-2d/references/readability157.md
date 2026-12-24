# 机械图纸可读性 · 1.5.7 本地复核

先让读者在目标纸幅上分清轮廓、虚线、剖切和标注。总图保留各视图的方位关系，放大图按名称和编号回指总图，跨页不得靠相对位置推断投影。

1. 规划时确认成图纸幅、单位、投影和打印比例。本项目 A3 分视复核页目标为字高至少 2.5 mm，视图短边至少 15 mm、长边至少 45 mm。它们是本地筛查阈值，不能代替适用标准和合同。密集小孔、薄壁、剖面填充即使过线也应放大抽看。美制模型按 25.4 mm/in 处理，纸面字高按纸面比例还原。
2. 自动检查实际 DWG 保存重开后的 DXF、表格单元、尺寸块文字和字框。两字框间隙在 0.2 mm 内或受检线进入 0.15 mm 缓冲区须回查。`SMALL_TEXT` 或 `TEXT_OR_STROKE` 停交。`ENLARGE` 仅允许保留总图作定位，另出可辨分视页。禁止删线、白块遮盖、改尺寸文字或改变几何比例解决拥挤。
3. 仅针对 1.5.7 已独立复验的机械四视图输出目录，先用 `draft157.py` 完成主图和独立校核。有 `enlargement_required` 时从绘图技能的 scripts 目录执行以下命令，输出到新目录。需要相同 AutoCAD 后端、插件和 Poppler。EN-M 的 4:5 仅作细长件复核比例，交付应按项目指定比例另核。

```powershell
python -B reading157.py "<已验证样件目录>" --out "<新分视目录>" --dll "<CadReview14.dll>"
```

4. 每张分视图须重开，按层一一比对几何，只允许平移。单独比对不可见边、剖面填充环、中心线、剖切路径、单位、尺寸和印迹。任一失败保留 HOLD。检查 PDF 实际大小和局部放大，确认文字顺序、引线归属、方向和密集区。检查图框内文字及表格，不能把检测到的字高当作每个字形都清楚的证明。母图自身缺陷仍靠独立 STEP 校核发现。回读通过只到 REVIEW。

## Drawing readability

Plan the sheet size, units, projection and scale first. Keep the master as an orientation map. These local A3 review targets are 2.5 mm lettering and at least 15 mm by 45 mm for a view, in either orientation. Check text boxes, table text, dimension blocks, line intrusions and the plotted PDF at actual size. Hold for collisions or undersized text. Supplement small views using the command above with the verified case directory, a fresh output directory and the native AutoCAD plug-in. Never hide strokes to make space. Reopen each sheet and compare visible and hidden paths, hatches, axes, cut route, units and dimensions with the independently checked master. Inspect dense features visually. No automatic manufacturing approval.

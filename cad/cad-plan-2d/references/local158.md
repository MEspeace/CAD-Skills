# 局部图与纸面布置 · 1.5.8 本地版

用于已取得 STEP 的机械审图。CN-M、ISO-M、EN-M、DE-M、UK-M、US-M、JP-M 按对应地区卡执行，项目投影、计量单位和批准版次单独确认。先读[独立核对](offset157.md)和[纸面要求](readability157.md)。

1. 先出三视和 A-A 阶梯剖，保留方位、剖切路线和清单。用原 STEP 检查视向、切深、后方遮挡和实体干涉。分段落空或不同证据冲突则停止当前方案，改候选须重验。不得为消除错误而删线。
2. 外形可辨但纸面拥挤时先放大。俯视图和 A-A 沿相同方向观察时，以可见线、隐藏线和实际剖线的局部长度及材料占比选取同一个 B 窗口。窗口只落在一段内，不能跨阶梯。保留外部索引和坐标。取图四角不能当成轮廓或尺寸基准。
3. 仅在已知切深、局部确有材料变化，波浪线采样能在观察者一侧找到实体支撑时，采用 B2 局部剖视。波浪线内保留截交与后方可见边，外侧保留原投影含隐藏线。填充限于真实材料。证据不足改用相应 A-A 剖面局部放大，明示 SECTION LEG。B1 始终保留同一窗口的原俯视。两图同尺度，不得混用尺寸单位。
4. 将实际直段和台肩坐标作为候选，在图形外排尺寸。检查文字、引出线、尺寸线、图框和已有标注。外廓尺寸按 STEP 极值核对，候选长度不可用裁剪端点。没有安全空间就保留依据表并列待核，禁止手工覆盖原生尺寸。投影长度不等于加工要求。采样、过滤候选不能证明完整标注。
5. 另给主视与 A-A 同页大图，以及右视图。B 索引给完整俯视。先审 DWG 保存重开数据，再复核 PDF。对母图按层独立裁剪，双向核对边、重数、位置、填充边界与角度。反投至三维实体抽查材料，薄壁另取内部点。没有有效材料见证不通过。图幅 A3，2.5 mm 字高仅作本项目筛查目标。

## 从绘图技能目录运行

依赖和安全边界见 cad-draw-2d 的 references/run157.md。使用新的输出目录，已有的命令和源文件保持不变。

```powershell
./native/build.ps1 -OutDir ./build
python -B scripts/draft158.py part.step --profile CN-M --title PART --projection first --legs 3 --dll build/CadReview14.dll --out review158
```

可用 `--variant 1` 选择不同自动视向，或 `--route approved-route.json` 指定与 STEP 摘要绑定的既定剖切路线。自动选段只供复核。退出码 2 表示 REVIEW，1 表示 HOLD。依次读取 status.json、master、plates 和 full。若缺少源模型、视图不在工作流范围内、缺失真实切深或纸面冲突无法解决，保留待核项。当前仅覆盖一个重点窗口、平行阶梯剖、已知坐标系与本工具生成的版式，不对陌生 DWG 任意改图。

## English

For the seven mechanical profiles, confirm projection, units and revision before drawing. Run the command above from cad-draw-2d with a new destination and a trusted STEP model. The independent master check comes first. Select one dense top-view window inside a single verified offset-section leg. B1 preserves the exterior. B2 shows a local break only if material, depth and near-side support are evidenced. Otherwise B2 enlarges the corresponding section leg. Keep the crop markers separate from geometry. Use only real feature endpoints, check native dimension text and position, and re-open each DWG. Check missing, extra and coincident strokes before union. Compare the hatch with the source and probe the STEP solid. The A3 readability targets are local review criteria. Codes 2 and 1 mean REVIEW and HOLD respectively. No automatic manufacturing approval or arbitrary DWG editing.

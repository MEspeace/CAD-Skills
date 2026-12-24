# 多区域联合排版、尺寸与断裂 · 1.5.9

用于 CN-M、ISO-M、EN-M、DE-M、UK-M、US-M、JP-M 机械审图。先确认单位、投影、视向与材料依据，再按[单局部视图原则](local158.md)和[可读性](readability157.md)确认母图。已有长轴优先判断能否走[断裂专用流程](shaft159.md)。

1. 先从原始 STEP 核对母图，不允许从已知错误的母图衍生局部放大。拒绝未经确认更换项目指定的视向、切深或单位。未知装配语义不得自动补猜。
2. 在同一方向试选 2 至 3 个分离的局部区域。按真实路径长度、独立边数、隐藏线、剖切证据、纸面比例与空白带比较布局组合。仅将有证据的区域列为放大候选。优先俯视与 A-A 同向组合。过于狭长时再试主视或右视外形。稀疏图可无局部页，有需求却无可行排版时 HOLD。
3. 每个局部视图在索引图对应单独字母与定位角。在图框外侧布置索引，禁止引线指到其他窗口。放大页保持方向和真实模型坐标，统一纸面比例。第一处可为已有剖面段放大，或在证据足够时做一个波浪线局部剖视。其余为外形放大。不得强行补出开口、台阶或裁剪轮廓。
4. 标注不得引用裁剪或波浪线端点。按实际 DWG 重开后的原生文字和测量值验收，CAD 毫米与英寸固定按 25.4 换算。单体追加[加工特征与逐面登记](size159.md)。逐面登记只说明有记录，工艺待核面、材料、配合、公差和表面要求另需依据。多实体表不是机加工清单。
5. 细长薄板有密集特征时优先做连续分段，每段实图保留 8 mm 纸面重叠。用重叠量和整段投影验证没有跳段。等截面长轴可以有条件地省略中段。需查明省略实体与真实实心柱完全相符，并验证断口与真实全长。两种办法不得混用。
6. 独立回读 DWG 后核对索引字母、引线终点、窗口关系、比例、来源、分层路径、缺边与重复边、填充、切深、见证点、尺寸锚点和打印墨迹。出现 HOLD 时保留失败证据，修改后重新生成并复核。不使用失败页替代交付页。

## 本地运行

在 cad-draw-2d 根目录使用 AutoCAD 2024 对应的本机后端，依赖与 1.5.8 一致。用新目录保存。长轴专用命令见 [shaft159](shaft159.md)。

```powershell
./native/build.ps1 -OutDir ./build
python -B scripts/draft159.py part.step --title PART --profile CN-M --projection first --out review159 --dll build/CadReview14.dll
```

自动路线只供评审。可使用 --route 传入已批准且与 STEP 摘要相符的路线，或用 --variant 及 --legs 探索其他提案。退出 2 表示 REVIEW，1 表示 HOLD。检查 status.json，按 master、joint、full、sizes 和 tiles 顺序查图。NEEDS_DETAIL 的分视需要对应连续展开页通过后才能计为完整复核。没有适用内容的目录可缺省。

## English

Check units, projection, revision and the original STEP first. Select two or three disjoint targets in one parent orientation and fit their callouts and panels together. Reject an infeasible dense layout. Sparse drawings may need no detail. Only the first detail may expose a verified single cut leg, with a supported break where possible. Check native dimensions against real anchors. Verify stroke coverage in both directions, multiplicity, depth, hatching, print and units after reopening. Separate physical shaft breaks from overlapping strip enlargements. A full face inventory does not establish a complete manufacturing specification. Use the command above from cad-draw-2d. Choose a new directory. Exit 2 means REVIEW and 1 means HOLD. See [shaft checks](shaft159.md) and [feature evidence](size159.md).

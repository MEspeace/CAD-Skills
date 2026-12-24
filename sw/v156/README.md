# SOLIDWORKS 1.5.6 · 原生工程图与独立校核

测试范围为 [七组已知输入](../../examples/mechanical.txt) 及本机 1.5.5 的 A 版参数化零件副本。四种结构覆盖七个机械配置。真实工程图示例未随仓库提供。这条路径用于定向回归测试，未实现任意 SLDPRT 自动标注。

## 运行

在 MechanicalStudio 目录执行，默认使用已配置的同级 CAD142 Python 环境，也可传 `-Python`。离线核对需要 Python 3.12、[项目依赖](../../cad/requirements-advanced.txt) 和 PATH 中的 pdftoppm。原生部分另需 Windows x64、SOLIDWORKS 2025、对应的 .NET Interop、gb_a3.drwdot 和 Framework 64 位编译器。已启动 SOLIDWORKS 时返回错误，原有文档保持不变。

```powershell
./sw/v156/Run156.ps1 -Mode verify -Result ../outputs/SW-156-local
./sw/v156/Run156.ps1 -Mode build -InputRoot ../outputs/Mechanical-155 -Result ../outputs/SW-156-test
node sw/v156/ui.cjs ../outputs/SW-156-local
```

build 需要全新的输出目录和工作目录。工作目录默认位于 runs/1.5.6，可通过 `-WorkDir` 指定。Node 和 Playwright 仅用于可选图册检查。验证命令只重算导出物，原生引用是否正确仍需在实际重开时验证。编排入口已完成预检查和离线验证，本机实际绘图、故障、重开与采集阶段按相同子命令分步运行。

## 正常、变更和反例

1. 校验 1.5.5 输入摘要。把 A 版复制到新的 A 和 B 目录，在两份副本内分别得到关联图。B 版的零件先改真实尺寸，再重建与保存。仅在本批次已知的方程约束下隐藏沉孔重复的横纵定位。回读实际配置参数、可见文字、单位、数量前缀和图纸引用。
2. 在前视图生成原生 A-A 全剖。转接板选择上排安装孔，Y 等于纵向孔距的一半。箭头向 −Y，因此保留下方实体和凸台。其他零件以 Y=0 剖切。首次测试确认改纵距后原生切线可能仍在原位。实测带连接线的单段切线能用 `SetLineInfo` 按当前图样的返回数组更新，随后执行 EditRebuild3、ForceRebuild3 并重开复验。初期无连接线双段样式曾重建失败，不能硬套六个坐标。可参看 [SOLIDWORKS API 的 SetLineInfo 说明](https://help.solidworks.com/2024/English/api/sldworksapi/SolidWorks.Interop.sldworks~SolidWorks.Interop.sldworks.IDrSection~SetLineInfo.html)。
3. 从需求独立重建实体，实际导出 STEP 与参照实体双向相减。按规定的视向逐项检查正投影矩阵、配置、投影布局和单位。裁切半实体后用 Open Cascade 消隐，与剖视可见边双向比较，另用切平面交线核对断面填充边界。纸面轮廓测试阈值 0.01 mm。检查中心交叉笔画或圆周阵列的径向线与公用节圆。轴测只查可见线打印印迹。
4. 尺寸按实际参数名、草图或特征及所属视图对应。对照输入值、模型驱动值、标注数值、实际显示文字、DXF 几何测量和匿名块文字，避免把 4X 的 4 当直径。分开比较公英制、数量和直径前缀。图纸缩放不改变标注值。
5. 将图模搬到结果目录，在独立进程中先开 SLDDRW，复查真实引用路径、投影、配置、中心位置和全部可见尺寸。另在试验目录的真实 B 图副本中隐藏中心孔直径，再保存、重开和导出。验收函数必须指出所缺的确切尺寸。错图仅保留在试验区。中央记录保存故障文档摘要和拒绝项。
6. 整理输出时只清理 PDF 作者与 DXF 最后编辑人字段，要求 254 dpi 两次渲染逐像素一致，再验证图面。原生文档的二进制内部元数据不做自动清理。成果仅限本机。

## 2026-12-24 实测与限制

同批 14 套原生图模和 14 个全剖均完成搬移复查，128 个可见关联尺寸、27 个实际改参后的数值变化、74 个中心位置、56 个独立几何视图、279,502 个打印可见线采样点。210 个内存反例和 7 份故意漏标的真实 B 版工程图均被拦截。离线图册测试覆盖 21 张预览和 93 个不同文件链接。

转接板、法兰、腔体和轴使用预定义的尺寸分区。自动位置间距检查不是任意文字及引线的完整碰撞检测。未逐项批准加工基准、材料、公差、表面和装夹。未做任意未知拓扑、装配配合或所有多配置的验证。切线跟随在受控批处理中完成，未部署后台实时服务。原生剖视标题可能沿用本机语言。全部输出为 REVIEW。

## Independent checks

SOLIDWORKS creates native, linked drawing dimensions and one full section per drawing. The audit rebuilds intent from the original dimensions, checks retained-half projection and intersection boundaries separately, then compares unit-aware text, DXF measurements, center strokes and visible PDF contours. A new process opens relocated drawings first. The supported matrix covers seven controlled A/B pairs across four part families. Metalworking requirements and production approval remain project-specific.

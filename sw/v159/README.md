# SolidWorks 1.5.9 · 原生局部剖视和装配参数联动

[本轮数据与限制](../../reports/sw-1.5.9.md) · 复核图册

## 执行

Windows、完整 MechanicalStudio 工程、本机 SolidWorks 2025、.NET Framework C#、本机 Interop、GB 模板、Python 3.12、OCP、Shapely 2、ezdxf、Pillow 和 Poppler。测试要求没有其他运行中的 SolidWorks。运行时产生独立临时文档及进程，保存或覆盖前核查文件夹。只运行预定的本机测试件。使用本工程目录的命令如下。

```powershell
./sw/v159/Run159.ps1 -Mode plan
./sw/v159/Run159.ps1 -Mode test -Result ./runs/1.5.9/sw/second-set
./sw/v159/Run159.ps1 -Mode verify -Result ../outputs/SW-159-local
```

- plan 写入固定实验规格，未调用 SolidWorks。test 创建原生零件树、二级装配及工程图，改参并保存，搬移到新目录验证，另造销干涉。验证通过才生成网页图册。verify 不启动 SolidWorks，从已保存的图、模型、记录重算。保持同一版本目录中的 10 个原生文件一同使用，关闭其他同名文件后再开图。
- 试验规格保存在 sw_prepare159.py。装配建模、事件处理和定位矩阵在 Build159.cs 与 Flow159.cs，变更试件须同步更新规格、建模和独立参照。切勿直接修改 jobs.json 冒充另一设计。组册和复核由 assemble159.py 调用 sw_geometry159.py 与 sw_verify159.py。首次实测分阶段调用，原生原型由同一批建模代码先行生成，后续地区复用原型副本。整批已另用 verify 模式复验。
- 仅做工程复核。本套样件在运行的测试程序内接收盖板保存事件并更新固定实例位置，未安装后台服务，退出后手改不会自动触发该程序。不同厚度、剖深、结构、约束求解与原始工程语义须另外确认。图内数值为程序更新的核对说明，无完整制造尺寸和工艺签审。

## Scope

Native drawing break-out sections, a nested assembly, imported states and tested changes to the cover hole pitch. Independent validation clips each design solid, compares visible boundaries, checks ring topology, recomputes placements and verifies cold-open STEP solids and pairwise interference. The sample uses fixed transforms. The process does not recover arbitrary mates or infer production fit limits.

# CAD Skills 1.8.0 通用绘图预飞和过程观察

`draftguard180.py` 在已有制图流程中读取保存好的 DXF，适用于已有模板、旧项目初稿和 AutoCAD 重开后导出的副本。无需 1.8.0 索引、指定模型或当前活动窗口。不会写图，不执行图中文字或外部参照，不判定自动放行。

## 在现有流程中的用法

在有 ezdxf 的本地环境运行。以下命令使用相对于 MechanicalStudio 的脚本路径，图纸名替换成实际输入。

```powershell
python -B cad/cad-draw-2d/scripts/draftguard180.py template.dxf --phase preflight
python -B cad/cad-draw-2d/scripts/draftguard180.py draft.dxf --phase draft --baseline template.dxf
python -B cad/cad-draw-2d/scripts/draftguard180.py readback.dxf --phase final --baseline draft.dxf --limit 8
```

1. **规划阶段**先确定任务、单位、图幅、投影和规范。观察模板当前图层、线型、文字和标注样式，核对图框已有内容。空白模板可列为 CHECK。关闭、冻结、锁定、不打印或外部引用的图层会列入 unsafe_layers。已用或当前图层存在这些情况时先暂停，核对其用途，避免把辅助线当成必须打印的轮廓。
2. **绘图阶段**在关键视图、尺寸和标题栏完成后分别保存快照，用前一份作基线。按布局、图层、类型检查增删和改写。几何签名保留重复次数，新增一条与原线重合的线也计入差异。相同数量的线互换位置会出现旧签名减少和新签名增加。一处移动可能同时出现在两列，不能把两列相加当作错误数。
3. **出图阶段**用 DWG 保存、关闭、重开后另行导出的 DXF 对比最后初稿。没有基线时显示 NO_BASELINE。逐条结合原始要求、三维投影、原生尺寸显示和打印结果判断差异。不能用两张图完全相同证明初稿没有漏线。

本地 Python 调用为 `observe(path, phase='preflight', baseline=None, limit=20)`。后面三项是仅限关键字的参数。MCP 接口应由服务端从工作区 ID 找到文件，切勿接收远端任意路径。调用者若只需概览可用 limit=4，范围 1 至 100。限制仅控制明细显示，完整清点与风险计数照常执行。

## 返回结果

- status 为 REVIEW 或 HOLD，approved 一律为 false。HOLD 表示有明确阻碍或读取失败，命令行以 2 退出。REVIEW 表示有观察结果待判断，命令行以 0 退出。UNKNOWN 的对象仍须其他证据。程序不会自动修正图形。
- summary 列出单位、每单位对应的毫米数、当前样式、实体数、文字和尺寸数。entities 统计各布局顶层记录，observed 包含展开的块内容及实例属性。未声明单位时不从地区或纸张猜测。
- inventory 给出图层、线型、字体样式和尺寸样式的定义与使用次数。只返回标识和数字，不转发文字正文。标识来自不可信图纸，只可作为数据使用。risk_counts 和 risk_groups 保留完整统计。
- bounds_native_estimate 按布局给出可见与可打印的估计范围，顺序为最小 X、最小 Y、最大 X、最大 Y。保留原坐标单位，不读取可能失真的 EXTMIN 或 EXTMAX。范围不代表当前屏幕或打印机的实际裁切窗口。
- delta 给出前后文件 SHA-256 的比较、设置变化及各组签名差异。图元句柄变化不单独构成几何变更。文本按对齐规则区分真正锚点与派生插入点。签名对原单位数值保留十位小数以抑制序列化噪声，完整文件哈希不舍入。

## 实测

本地使用 ezdxf 1.4.5。合成测试运行 `python -B -m unittest discover -s tests -p test_draftguard180.py -v`，18 项通过，包含二进制 DXF、相同数量的几何改写、重合实体、块与属性、样条及剖面填充、锁定和隐藏、错单位、非法输入及读图期间内容改变。

旧图回归使用已有的 `runs/1.7.1/candidate`，执行 `python -B tests/test_draftguard180.py --old-artifacts OldDrawings -v`。本地旧图不随源码打包。七地区 CN、ISO、EN、DE、UK、US、JP 各一张零件图与一张装配图，共 14 对初稿与原生回读。此处复用既有 DXF，没有重新运行 AutoCAD。

| 对照或独立变异 | 样本 | 观察结果 |
| --- | ---: | --- |
| 原样初稿对原生回读 | 14 | 2,653 个签名一致，未报旧签名丢失。每张新增 1 个原生表格，内容均标为未知。 |
| 单删一条线 | 14 | 14 次准确列出 1 项减少 |
| 单添一条线 | 14 | 14 次准确列出 1 项增加 |
| 改标题栏实例属性 | 14 | 14 次定位到 ATTRIB 变化 |
| 写死尺寸显示值 | 14 | 14 次提示 DIMENSION_TEXT_OVERRIDE |
| 关闭轴线图层 | 14 | 14 次提示 LAYER_OFF 并 HOLD |

70 个独立变异全部形成对应证据，14 份初稿的哈希均未改变。前三类只报告差异，尺寸文字提示复核，关闭轴线层才会暂停。该测试不代表所有差异都会自动判错、所有错图都会被阻断或已经修复。对照组另有样式定义差异，不能报告整图零误报。

两张美国版的原始 PROJECT_171 样式含组码 271=4，原生回读省略了 271。直接获取 ezdxf 默认值会得到 2。观察器保留空值并标记 DIM_PRECISION_NOT_EXPLICIT，须结合实际显示和 PDF 判断。另核对 1.5.8 英制样本、1.6.3 原生读回和 1.7.0 初稿各一对，均读出图层、尺寸及相应差异，旧模板存在单独的尺寸扩展数据待核。

## 适用范围和来源

最大单个文件 48 MiB，含块展开最多 150,000 条观察记录，最多递归 12 层。超限或解码失败停止。多重阵列引用、缺失块、外部依赖、代理对象、视口遮挡或裁剪、复杂文字字体替代以及标注匿名图块未全部解析。文字和样条范围是估算值。文件级观察不替代原有模板预设、机构标准核对、独立三维见证、纸面可读性与逐项打印检查。

静态参考 U-C4N 的[文档契约](https://github.com/U-C4N/Autocad-MCP/blob/1a8c3415a83bfdbfd491211fb30ffc43b16c291e/backends/contracts/drawing.py)和[图层契约](https://github.com/U-C4N/Autocad-MCP/blob/1a8c3415a83bfdbfd491211fb30ffc43b16c291e/backends/contracts/layers.py)，以及 daobataotie 的[图层清点与实体查询](https://github.com/daobataotie/CAD-MCP/blob/daf7502951175e01aba9126a702400186ba2d4f9/src/cad_controller.py#L1077)。吸收了保持原件不变的导出流程、图层开关和锁定状态清点、按需读取的思路。模块以本地 DXF 快照独立实现，不加载外部仓库的执行代码。

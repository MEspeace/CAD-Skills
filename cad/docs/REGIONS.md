# 14 套地区规则卡 / 14 regional profiles

[中文首页](../README.md) · [English](../README_EN.md) · [双语索引 / Index](../cad-plan-2d/references/index.md) · [JSON](regions.json)

同一配置各出中文和英文一张图，语言切换保留标准编号、版次、源单位、比例和图形。以下是软件回读验证，标准条文、项目适用性和工程签发仍需按合同原件核实。

Each profile has two separate sheets. Language changes the labels while profile, edition, input units, scale and geometry stay fixed. This test checks file integrity. Review standards, project applicability and engineering approval separately.

| 配置 / Profile | 中文卡 | English card | 图纸单位 / Unit | 比例 / Scale | 每张尺寸 / Dimensions | 版次 / Edition |
|---|---|---|---|---|---:|---|
| CN-M | [中文](../cad-plan-2d/references/profiles/CN-M.md) | [English](../cad-plan-2d/references/profiles-en/CN-M.md) | mm | 1:1 | 5 | 项目复核 / Review |
| CN-A | [中文](../cad-plan-2d/references/profiles/CN-A.md) | [English](../cad-plan-2d/references/profiles-en/CN-A.md) | mm | 1:50 | 4 | 项目复核 / Review |
| ISO-M | [中文](../cad-plan-2d/references/profiles/ISO-M.md) | [English](../cad-plan-2d/references/profiles-en/ISO-M.md) | mm | 1:1 | 5 | 项目复核 / Review |
| ISO-A | [中文](../cad-plan-2d/references/profiles/ISO-A.md) | [English](../cad-plan-2d/references/profiles-en/ISO-A.md) | mm | 1:50 | 4 | 项目复核 / Review |
| EN-M | [中文](../cad-plan-2d/references/profiles/EN-M.md) | [English](../cad-plan-2d/references/profiles-en/EN-M.md) | mm | 1:1 | 5 | 项目复核 / Review |
| EN-A | [中文](../cad-plan-2d/references/profiles/EN-A.md) | [English](../cad-plan-2d/references/profiles-en/EN-A.md) | mm | 1:50 | 4 | 暂缓签发 / Hold |
| DE-M | [中文](../cad-plan-2d/references/profiles/DE-M.md) | [English](../cad-plan-2d/references/profiles-en/DE-M.md) | mm | 1:1 | 5 | 项目复核 / Review |
| DE-A | [中文](../cad-plan-2d/references/profiles/DE-A.md) | [English](../cad-plan-2d/references/profiles-en/DE-A.md) | mm | 1:50 | 4 | 暂缓签发 / Hold |
| UK-M | [中文](../cad-plan-2d/references/profiles/UK-M.md) | [English](../cad-plan-2d/references/profiles-en/UK-M.md) | mm | 1:1 | 5 | 项目复核 / Review |
| UK-A | [中文](../cad-plan-2d/references/profiles/UK-A.md) | [English](../cad-plan-2d/references/profiles-en/UK-A.md) | mm | 1:50 | 4 | 暂缓签发 / Hold |
| US-M | [中文](../cad-plan-2d/references/profiles/US-M.md) | [English](../cad-plan-2d/references/profiles-en/US-M.md) | in | 1:1 | 5 | 项目复核 / Review |
| US-A | [中文](../cad-plan-2d/references/profiles/US-A.md) | [English](../cad-plan-2d/references/profiles-en/US-A.md) | in | 1:48 | 4 | 项目复核 / Review |
| JP-M | [中文](../cad-plan-2d/references/profiles/JP-M.md) | [English](../cad-plan-2d/references/profiles-en/JP-M.md) | mm | 1:1 | 5 | 项目复核 / Review |
| JP-A | [中文](../cad-plan-2d/references/profiles/JP-A.md) | [English](../cad-plan-2d/references/profiles-en/JP-A.md) | mm | 1:50 | 4 | 项目复核 / Review |

## 实机记录 / Local evidence

- Windows x64、AutoCAD 2024 Core Console。新建并重开 28 张 DWG，打印 A3，回读 DXF。每种语言各 7 张机械、7 张建筑。两套技能的地区卡逐字节比对。条款号、数字、版次、原始 URL 和 3 项暂缓签发条件均做了双语核对。
- 14 对图纸的 775 个非文字图元按身份一一比较，126 个原生尺寸单独核对实测值、单位和数字显示。合计 336 个预设几何检查。另取 28 份重开后的 DXF 副本，各改错一个尺寸块，28 份均报出 DIM_TEXT。改错样本未计入 28 份 DWG 的正常回读。
- 机械样例采用不同尺寸的法兰轴套端视图和轴向剖面，建筑样例采用不同开间的工作室平面和东立面。美制图的源坐标是毫米，输出为十进制英寸，19.05 mm 对应 0.75 in。德国机械样例验证小数逗号。示例投影法和幅面按测试输入给定。建筑样例不模拟完整施工资料。三项版次暂缓保留，未做项目级合规认证。

Windows x64 and AutoCAD 2024 Core Console produced 28 DWGs, reopened each one, plotted A3 and exported a readback DXF. Both languages cover seven mechanical flange sections and seven architectural plans with elevations. A total of 775 non-text entities were paired across languages. We checked 126 native dimensions and 336 geometry assertions. Each of 28 separate DXF copies received a single stale dimension label. All 28 triggered DIM_TEXT. US fixtures convert millimetre source values once into decimal inches. A German example exercises decimal commas. Projection and sheet conventions here are test inputs. No project certification is implied.

## 剖视补线复核 / Section edge verification

第一轮法兰轴套的二维模板只生成剖面区域，遗漏了后半体的 6 段可见孔口边缘。CN-M 的中心孔有 2 段各 40 mm，两个螺栓孔合计 4 段各 12 mm。修复后对 7 套机械配置的中英文图逐张重出，用源尺寸独立重建实体，切去前半部，再投影剩余半体并消隐。用回读 DXF 的实际可见边与投影双向比对。14 张最终机械图均未发现超过 0.001 mm 计算阈值的漏线或多线。该阈值仅用于本例的几何计算。

An early drawing template omitted six visible rim edges behind the cutting plane. The CN-M sample lacked two 40 mm edges at the central bore and four 12 mm edges at the mounting holes. All 14 mechanical sheets were redrawn. A separate solid model built from source dimensions was cut in half and projected with hidden lines removed. Comparing its visible edges against the reopened outlines in both directions showed no missing or extra lengths outside the 0.001 mm computational threshold. This result covers the specific flange fixtures.

[美制机械 / US mechanical](images/us-mechanical.png) · [欧洲建筑 / European architecture](images/europe-architectural.png)

## 复跑 / Reproduction

使用[安装指南](SETUP.md)配置高级依赖和本机插件。在仓库根目录用全新的输出目录执行。Run from the repository root with the advanced interpreter and the locally compiled bridge described in [Setup](SETUP.md). Use fresh output directories.

~~~powershell
& $python cad-plan-2d/scripts/project.py JP-M --lang en
& $python cad-plan-2d/scripts/project.py DE-A --lang zh
& $python tests/test_regions.py
foreach ($region in 'CN','ISO','EN','DE','UK','US','JP') {
  foreach ($disc in 'M','A') {
    foreach ($lang in 'zh','en') {
      $profile = "$region-$disc"
      & $python examples/regional.py $profile --lang $lang --native --out "artifacts/regions/$profile/$lang"
      if ($LASTEXITCODE -ne 0) { throw "Check $profile / $lang" }
    }
  }
}
~~~

去掉 --native 可仅生成 DXF。中文显示依赖本地宋体 simsun.ttc 或用户验证的等效字体。每个目录查看 job.json、result.json、drawing.dxf 和 native 下的 DWG、PDF、measured.json、readback.dxf。ROUNDTRIP_OK 只说明文件字段回读一致，签发条件以 preflight 与 flags 为准。

Omit --native for DXF only. The fixtures reference the local SimSun font for Chinese labels and the diameter glyph. Verify any font substitution. Check job.json, result.json, drawing.dxf and the native DWG, PDF, measured values and DXF. ROUNDTRIP_OK concerns the checked fields. Read preflight and flags for edition holds.

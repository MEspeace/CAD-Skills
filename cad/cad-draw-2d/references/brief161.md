# 文字生成板件三视图 · 1.6.1 本地复核

用途是把明确的中英文板件要求转成可核对的特征、坐标表、三维 STEP 见证实体和原生 AutoCAD 图。使用前读取目标地区卡和纸面可读性规则。仅支持受控描述，不能承诺读懂任意工艺文本。

## 规划与澄清

1. 把原文保存为 UTF-8。请求中要有板形、长宽厚、单位和原点。地区与投影法通过命令参数明确给出。规定正面为 XY 面，X 向右、Y 向上，Z 由毛坯背面向正面。左下角为 XY 零点。要切掉左下角时需声明原点在毛坯或外接矩形上。
2. 先用 `--plan-only` 检查 `spec.json`。逐句证据保留在 evidence，展开后的孔、槽和边界记录带原句序号及规则。全局支持 mm、cm、in，局部可显式标单位。英寸按 25.4 mm 换算。输入小数用点，逗号只在坐标内分隔 X 和 Y。样张 DE-M 坐标表按小数逗号显示。
3. 一条特征要求用一整句，句号、分号或换行分隔。板上贯穿角阶写明角位、宽高及贯穿。边缺口写明侧边、中心轴和矩形贯穿，缺口宽度沿边测，深度在板面内。圆孔写孔心和直径。等距孔排给首孔、正方向、间距和数量。盲孔必须明确从正面加工、平底和深度。柱形沉孔需给通孔直径、沉孔直径、方向和深度。腰形通槽须写中心、水平或垂直、圆端、端到端总长和宽。
4. 缺项、未知词、否定、混淆的定位、重叠、越界、螺纹、锥形沉孔、未支持的倒角和工艺要求均停下。只向用户集中确认会改变结果的事项。不得为了让解析通过而擅删文字、擅自补齐长度、投影、孔型、单位、精度或材料。若助手整理了原文，须同时保留原文、整理稿及两者对应关系。软件只检查传入的文本。
5. 通过后新建不同输出目录。原生回读检查实体点和体积、可见与隐藏投影、原生尺寸定义点与显示值、圆和圆弧、实际表格文字、标签及电子打印。表中 X、Y 为孔槽中心或切除矩形的最小角坐标。A、B 按表下注解区分尺寸。Z 为从正面切入的深度。圆孔组按独立孔展开。

## 中文示例

```text
画一块长 176、宽 100、厚 14 的板，单位毫米，以左下角为原点。
右上角切去宽 34 高 22 的贯穿台阶。
孔心 (22,22) 和 (22,78)，各开直径 10 的通孔。
中心在 (88,50) 开总长 54 宽 14 的水平腰形通槽。
从正面中心在 (146,26) 开直径 8 的通孔带直径 16 深 5 的柱形沉孔。
```

可组合的其他独立句式包括 `上边中心在 X=80 处切去宽 32 深 24 的矩形贯穿缺口。`、`从 (24,22) 起沿 +X 方向间距 56 开 3 个直径 12 的通孔。`、`从正面中心在 (28,72) 开直径 18 深 7 的平底盲孔。`。应先检查新增特征与其他位置是否冲突。

## English example

```text
Draw a plate with length 7, width 4, thickness 0.5. Units in. Datum lower left.
Top edge centered at X=3.5: rectangular through notch width 1, depth 0.5.
Front face centers (1,1) and (1,3): through holes diameter 0.375 with counterbore diameter 0.625 depth 0.25.
Center (3.5,2): horizontal obround through slot overall length 2 width 0.5.
Center (152.4 mm,2): through hole diameter 0.5 in.
```

## 运行 / Run

在 cad-draw-2d 根目录执行，需要项目 Python 依赖、AutoCAD 2024、可信原生插件和 Poppler。示例中的参数对应中文版，英文示例用 US-M 与 third。

```powershell
./native/build.ps1 -OutDir ./build
python -B scripts/brief161.py request.txt --profile CN-M --projection first --out preflight --plan-only
python -B scripts/brief161.py request.txt --profile CN-M --projection first --out drawing --dll build/CadReview14.dll
python -B scripts/brief161.py request.txt --profile CN-M --projection first --out drawing --verify
```

退出值 0 为 PLAN_ONLY，2 为 REVIEW，1 为 HOLD 或未完成。检查 status.json 与 audit.json。完整工作树的 --verify 复核已保存的回读数据和文件摘要，不启动第二次 AutoCAD 编辑。编辑 DWG 后必须重新保存、重开并提取新证据。每张目前最多 10 项互不接触的特征，0.02 mm 是相邻特征筛查间隙，非生产公差。仅支持一张 A3 范围内的受控板件，孔槽位置依坐标表，三个原生线性尺寸为外廓长宽厚。未推断材料、配合、表面、刀具半径、内角圆角、粗糙度或工艺要求。

Use a UTF-8 brief and keep the original text. Require explicit stock, length, width, thickness, units, coordinate datum, profile and projection. One feature clause per sentence. Write the location as a centre, specify row count, pitch and direction, and distinguish through holes from flat-bottom blind holes. A counterbore requires two diameters, entry face and depth. Give a slot's overall length, width and orientation. Unsupported or incomplete clauses, overlapping cuts and unverified geometry must stay on HOLD. The bounded parser exposes its original clauses and expanded features for review. The STEP witness and A3 drawing are review artifacts only. This workflow does not infer manufacturing intent.

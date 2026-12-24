# 二维制图交接

项目记录是一个 UTF-8 JSON 对象，或完整任务中的 project 字段。脚本不需要提示词、模型配置、三维输入或网络。按选定规则卡提取原始数据。示意、审查及正式交付区分记录，禁止为通过预检虚构材料和版次。

| 字段 | 解释 |
|---|---|
| profile | 14 个代码之一，其他项目用 CUSTOM，未知用 UNSET |
| purpose / template | 用途与模板来源。模板字段只记录依据，脚本未载入模板文件 |
| unit / output_unit | 源坐标单位和输出单位，mm、cm、m、in 或 ft，不填后者则同源单位 |
| scale | 纸面比例字符串，例如 "1:1" 或 "1:50"。模型几何按实际长度 |
| standards | 核过的编号与版次字符串数组。工具会提示本卡列出而项目未列入的项，不要盲目补上 |
| basis / unresolved | CUSTOM 记录依据，未决项用文字数组。无依据时使用 UNSET，保留审查 |
| view_scope | 单独视图用 single，正投影多视图用 multi。projection 为 first 或 third，left_view 为左视图位置 right 或 left |
| sheet / binding / margins_mm / weights_mm | 中国机械卡的图幅、left 或 none、左下右上边距以及纸面线宽组 |
| decimal_mark / decimals | 小数点或小数逗号、显示小数位数 0 至 8。JSON 数值本身始终用小数点 |
| measured / dimension_text | 同单位几何真值与需要核查的单个纯数字文字。显示位数和舍入需另判 |
| elevation_unit / elevation_value / elevation_mm | 建筑标高的书写单位、书写值和实际毫米值。grid 用英文逗号分隔轴号 |

运行 `python scripts/project.py CN-M` 查看标准索引与字段。读 JSON 的退出码 0 代表输入预检完成，1 为阻断错误，2 为仍有待核项。未定义的项目元数据不自动控制绘图，需在图元、样式和检查项中明确表达。

## 剖视图中的直径与小数

在轴向剖面中，明确表示圆柱直径的 linear 实体可指定布尔字段 `diameter_symbol` 为 true。只对有直径依据的测量使用，保留实测值占位。回读时核对直径符号、实测值和文字。仅当尺寸样式的 DIMZIN 允许省略小数前导零时，接受 .75 这类十进制写法。不按文字猜测单位。

## 绘图任务

根对象使用 project、entities、可选的 layers 和 checks。entities 中每个对象含唯一 id（1–64 个英数、点、短横线或下划线）、type、可选 layer 及下列字段。所有点为 [x,y]，长度和文字高度使用源单位。角度为从 X 正方向逆时针的度数。

| type | 额外字段 |
|---|---|
| line | p、q 两点 |
| polyline | points 点列，可选 closed 布尔值。闭合轮廓不能自交 |
| circle / arc | center、radius，圆弧另加 start、end 两个角度 |
| ellipse | center、major 半长轴向量及 ratio 短长轴之比 |
| spline | points，三次样条的拟合点，至少三点 |
| hatch | 简单多边形 points、pitch 线距和可选 angle。通用模式单边界平行填充，CN-M 可加 islands |
| text | p、value，选填 height、angle。单行字面量 |
| linear | p、q、base 基线定位点，可选 angle，水平为 0，垂直为 90 |
| diameter | center、radius，可选 angle。直径标注独立于圆，应分别建图元 |

CN-M 的扩展图层与关联见 [机械输入](cn-input.md)。通用模式默认层有 outline、fine、center、hidden、dim、text、hatch。用 layers 对象添加或覆盖工作层，例如 `{"wall":[7,0.7,"Continuous"]}`，顺序为 ACI 色号、纸面线宽毫米、线型 Continuous/CENTER/HIDDEN。层名用字母数字、点、短横线或下划线。默认线型与配色用于评审显示，不能据此推断合同要求。所有几何固定同一输出单位，内置标注按十进制输出。英尺英寸复合显示需外部适配。

checks 应来自原始要求，不能用程序结果充当预期。count 用 type、expected。长度类用 ids、mm、tolerance_mm。diameter 检查圆直径，measure 检查原生标注实测值，length 检查直线长度，distance 检查两圆心距，clearance 检查两圆心距减半径之和。

```json
{
  "project":{"profile":"CUSTOM","purpose":"孔位示意","basis":"示例尺寸表","unit":"in","output_unit":"mm","scale":"1:1"},
  "entities":[
    {"id":"A","type":"circle","center":[0,0],"radius":0.125},
    {"id":"B","type":"circle","center":[2,0],"radius":0.125},
    {"id":"AB","type":"linear","p":[0,0],"q":[2,0],"base":[0,-0.6]}
  ],
  "checks":[
    {"op":"distance","ids":["A","B"],"mm":50.8,"tolerance_mm":0.0001},
    {"op":"count","type":"circle","expected":2}
  ]
}
```

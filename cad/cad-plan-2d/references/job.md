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

## 示例

```json
{"profile":"CUSTOM","purpose":"审核传感器底座二维孔位","basis":"随附尺寸表 R2","unit":"in","output_unit":"mm","scale":"1:1","unresolved":["核对是否为通孔"]}
```

对该示意记录，尺寸可继续换算和复核，通孔状态保持未知。交给绘图工具时，另列每个几何要素的稳定编号、坐标、图层、闭合要求和尺寸检查值。

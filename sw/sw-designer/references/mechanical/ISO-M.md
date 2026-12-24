# ISO-M　国际 · 机械

## 依据与范围
- [ISO 128-2:2022](https://www.iso.org/standard/83355.html)
- [ISO 128-3:2022](https://www.iso.org/standard/83356.html)
- [ISO 5456-2:1996](https://www.iso.org/standard/11502.html)
- [ISO 129-1:2018](https://www.iso.org/standard/64007.html)
- [ISO 129-1:2018/Amd 1:2020](https://www.iso.org/standard/75971.html)
- [ISO 1101:2017](https://www.iso.org/standard/66777.html)
- [ISO 7200:2004](https://www.iso.org/standard/35446.html)
- [ISO 5455:1979](https://www.iso.org/standard/11500.html)

## 工作步骤
机械预检需要 unit、scale、projection（first 或 third）、left_view（左视图放置位置 left 或 right）和 template。第一角时左视图在右，第三角时在左。核实投影符号，不按国籍默认。核查外形、中心距、孔数、剖面、基准、尺寸链与实测值。

从合同或投影符号确定第一角或第三角。按 ISO 128-3 校核视图和剖切，尺寸表达同时核 ISO 129-1 及修订。按项目 GPS 依据处理公差，不从图形形状猜测基准。图号、修订与责任信息逐项映射到标题栏。

附加项目字段：gps_basis。字段为本工具的防错设计，不等于标准逐条要求。


## 补充证据与版次辨析
- [ISO 128-2:2022 §5.1 公开预览](https://cdn.standards.iteh.ai/samples/83355/10bb39d36fc34caeb80ecd25347ddb0c/ISO-128-2-2022.pdf#page=12)

仅在项目确认采用 ISO 128-2:2022 §5.1 时，三档特宽、宽、窄关系按 4∶2∶1 检查，示例 1.00、0.50、0.25 mm。不得将该三档关系强制用作中国机械图两档设置。



## SOLIDWORKS 原生评审预设
使用 ISO 基础样式，文档单位 mm，幅面 A3，默认第一角，俯视图在下，右视图在左。此为项目选择，须以客户批准的投影、图签、修订和模板为准。不得宣称已验证标准全文。

不要执行旧版 CAD 命令。纯三维零件无视图排列，投影必须在原生工程图复核。长度在 API 中按米传递，角度按弧度，体积按立方米。英制工程的同一零件只转换显示单位，不缩放实体。

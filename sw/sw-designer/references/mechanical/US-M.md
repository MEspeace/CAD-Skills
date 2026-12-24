# US-M　美国 ASME · 机械

## 依据与范围
- [ASME Y14.2-2014 (R2020)](https://www.asme.org/codes-standards/find-codes-standards/y14-2-line-conventions-lettering)
- [ASME Y14.3-2012 (R2024)](https://www.asme.org/codes-standards/find-codes-standards/y14-3-orthographic-pictorial-views?productKey=N00312)
- [ASME Y14.5-2018 (R2024)](https://www.asme.org/codes-standards/find-codes-standards/y14-5-dimensioning-tolerancing)

## 工作步骤
机械预检需要 unit、scale、projection（first 或 third）、left_view（左视图放置位置 left 或 right）和 template。第一角时左视图在右，第三角时在左。核实投影符号，不按国籍默认。核查外形、中心距、孔数、剖面、基准、尺寸链与实测值。

按 Y14.2 核图线文字，按 Y14.3 核正投影和图示，Y14.5 管尺寸与公差。先读图签，确认英寸或毫米、投影角和小数位规则。不得从小数位自行推断未注公差，不将 ISO GPS 的默认解释照搬到 ASME。

附加项目字段：gdt_basis, precision。字段为本工具的防错设计，不等于标准逐条要求。



## SOLIDWORKS 原生评审预设
使用 ANSI 基础样式，文档单位 in，幅面 ANSI B，默认第三角，俯视图在上，右视图在右。此为项目选择，须以客户批准的投影、图签、修订和模板为准。不得宣称已验证标准全文。

不要执行旧版 CAD 命令。纯三维零件无视图排列，投影必须在原生工程图复核。长度在 API 中按米传递，角度按弧度，体积按立方米。英制工程的同一零件只转换显示单位，不缩放实体。

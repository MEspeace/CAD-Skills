# JP-M　日本 JIS · 机械

## 依据与范围
- [JIS B 0001:2019](https://webdesk.jsa.or.jp/books/W11M0090/index/?bunsyo_id=JIS+B+0001%3A2019)
- [JIS Z 8315-2:1999](https://webdesk.jsa.or.jp/books/W11M0090/index/?bunsyo_id=JIS+Z+8315-2%3A1999)
- [JIS Z 8312:1999](https://webdesk.jsa.or.jp/books/W11M0090/index/?bunsyo_id=JIS+Z+8312%3A1999)

## 工作步骤
机械预检需要 unit、scale、projection（first 或 third）、left_view（左视图放置位置 left 或 right）和 template。第一角时左视图在右，第三角时在左。核实投影符号，不按国籍默认。核查外形、中心距、孔数、剖面、基准、尺寸链与实测值。

部品図与組立図分别检查，明确投影符号和单位。记录部品番号、注记字形、数量与装配明细对应关系，配合及表面要求只采用批准值。验证日文字体能显示「穴」「仕上げ」和直径符号，不能套用中国大字体。

附加项目字段：japanese_font, fit_basis。字段为本工具的防错设计，不等于标准逐条要求。



## SOLIDWORKS 原生评审预设
使用 JIS 基础样式，文档单位 mm，幅面 A3，默认第三角，俯视图在上，右视图在右。此为项目选择，须以客户批准的投影、图签、修订和模板为准。不得宣称已验证标准全文。

不要执行旧版 CAD 命令。纯三维零件无视图排列，投影必须在原生工程图复核。长度在 API 中按米传递，角度按弧度，体积按立方米。英制工程的同一零件只转换显示单位，不缩放实体。

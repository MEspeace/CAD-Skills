# CN-M　中国 · 机械

## 依据与范围
- [GB/T 14665-2012](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=70754D508B84180E47F16754F19E13CE)
- [GB/T 4457.4-2002](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=5B789BF5B537CF6F89B5D743DA71D883)
- [GB/T 4458.4-2003](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=08588A5F3FE19F16B9EE8D5D87E064D5)
- [GB/T 4458.1-2002](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=1B3AE836354647D640A592D775EDB683)
- [GB/T 1182-2018](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=C87A687A21B36E2F2D3A09BDF03DCA01)

## 工作步骤
机械预检需要 unit、scale、projection（first 或 third）、left_view（左视图放置位置 left 或 right）和 template。第一角时左视图在右，第三角时在左。核实投影符号，不按国籍默认。核查外形、中心距、孔数、剖面、基准、尺寸链与实测值。

按本版下方的机械执行卡选线组，校核框线、文字、实测尺寸和孔数。几何公差按 GB/T 1182 核对，缺少功能依据不得自己填写公差。

# 机械制图执行卡 · MI-GB-01

2026-12-23 核对。适用于 SOLIDWORKS 原生机械零件图。先查项目指定的标准、用途、单位和制图模板。以下为选用的有限规则，未覆盖整套产品标准。遇到行业专用法兰、承压件、配合等，须另有适用的设计规范、参数与审签。与旧例冲突时以本卡和项目确认的技术条件为准。

## 图线和文字
- GB/T 14665-2012 表 1、2、3 以及 GB/T 4457.4-2002。选第 5 组粗实线 0.50 mm、细线 0.25 mm，粗细比 2∶1。另可成组选择 0.70 / 0.35 mm。线宽为纸面值。
- 可见轮廓粗实线，尺寸线和尺寸界线细实线，不可见轮廓细虚线，中心线、对称轴与孔中心圆细点画线。圆心相交用长画。短小中心线可按第 4.2.3 节处理。检查线型比例和端部。
- A3/A4 选数字、字母 3.5 mm，汉字 5 mm。A0/A1 选 5 与 7 mm。实心箭头优先。机械图用简体中文，保持字体清晰，文字和标注不得相压。

## 幅面、视图和尺寸
- GB/T 14689-2008 表 4。留装订边 a 均为 25 mm，其余边 c 在 A0、A1、A2 上为 10 mm，A3、A4 上为 5 mm。不留装订边 e 在 A0、A1 上为 20 mm，A2、A3、A4 上为 10 mm。同一产品统一格式。图框用粗实线。
- 图形按真实毫米 1:1 建模，视图按表达需要选取，使用第一角画法时左视图排在主视图右侧，俯视图在主视图下方。剖切只填材料，剖面线用细实线。按 GB/T 14690 复核比例，不把布满图纸当作实尺打印。标题栏按项目模板和 GB/T 10609.1 审查。
- 尺寸以实际几何为依据，定位要完整，避免重复和封闭尺寸链。直径符号和孔数写成前缀，数值保留测量占位符 <>。圆周均布可用 EQS，板孔横纵距均为中心到中心。不得随意以硬编码覆盖尺寸。中心孔 H7 或轴 f6 只说明该要素公差带，不能据此认定完整配合制度。
- 不默认任何材料、强度、热处理、公差带、几何公差、表面结构、倒角、刃口间隙、最小壁厚或检验要求。功能不明标待定。几何符号使用正式标注工具，不用近似字符替代。自动输出只供校核，生产前由专业人员审签。
- 先做只读验证，核对对象类型、尺寸实测值、闭合性、孔距和边距，再检查打印可读性。禁止清空原图、批量关文档、改变全局安全设置、强制终止程序或以修复清理替代验证。

## 标准目录与核对依据
- [GB/T 14665-2012](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=70754D508B84180E47F16754F19E13CE)
- [GB/T 4457.4-2002](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=5B789BF5B537CF6F89B5D743DA71D883)
- [GB/T 4458.4-2003](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=08588A5F3FE19F16B9EE8D5D87E064D5)
- [GB/T 4458.1-2002](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=1B3AE836354647D640A592D775EDB683)
- [GB/T 4458.6-2002](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=98FC4489987C8309C89CC2816AFFCE9C)
- [GB/T 14689-2008](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=6C3BD0FCD8FFFE7CEC6404FB0180EA96&refer=outter)
- [GB/T 14690-1993](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=C111329A862219BCCCAAF32E14FF4CD0)
- [GB/T 14691-1993](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=44F8A8E5B9D37004AB8445B42992B1BC)
- [GB/T 10609.1-2008](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=0F8577CB9AB82D5819048A87920CABAB)
- [CAD 图线与字体，表 1 至表 3](https://www.mechdoc.cn/res/standard/drawingandaccuracy/GBT%2014665-2012%20%E6%9C%BA%E6%A2%B0%E5%B7%A5%E7%A8%8B%20CAD%E5%88%B6%E5%9B%BE%E8%A7%84%E5%88%99)
- [幅面与图框表 4](https://www.guanglu.com.cn/data/article/1387346133313036941.pdf)
- [尺寸注法及附录 A](https://skills.gdep.edu.cn/skills/portal/blob?key=908918)

## SOLIDWORKS 原生评审预设
使用 GB 基础样式，文档单位 mm，幅面 A3，默认第一角，俯视图在下，右视图在左。此为项目选择，须以客户批准的投影、图签、修订和模板为准。不得宣称已验证标准全文。

不要执行旧版 CAD 命令。纯三维零件无视图排列，投影必须在原生工程图复核。长度在 API 中按米传递，角度按弧度，体积按立方米。英制工程的同一零件只转换显示单位，不缩放实体。

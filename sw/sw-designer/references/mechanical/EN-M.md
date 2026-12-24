# EN-M　欧洲 EN · 机械

## 依据与范围
- [EN ISO 128-2:2022](https://store.uni.com/en/en-iso-128-2-2022)
- [EN ISO 128-3:2022](https://store.uni.com/en/en-iso-128-3-2022)
- [EN ISO 129-1:2019 + A1:2021](https://store.uni.com/en/en-iso-129-1-2019-a1-2021)
- [EN ISO 1101:2017](https://www.dinmedia.de/en/standard/din-en-iso-1101/258479779)

## 工作步骤
机械预检需要 unit、scale、projection（first 或 third）、left_view（左视图放置位置 left 或 right）和 template。第一角时左视图在右，第三角时在左。核实投影符号，不按国籍默认。核查外形、中心距、孔数、剖面、基准、尺寸链与实测值。

先核国家采标代号及合同修订，不从欧洲地域推断投影。视图和剖切核 EN ISO 128-3，尺寸按 EN ISO 129-1 的欧洲版年号及修订链，几何公差与项目 GPS 一起检查。不得把 ISO 129-1:2018 的年份直接写作 EN 年份。德国或英国项目优先比较 DE-M 或 UK-M。

附加项目字段：country, gps_basis。字段为本工具的防错设计，不等于标准逐条要求。


## 补充证据与版次辨析
- [ISO 128-2:2022 §5.1 公开预览](https://cdn.standards.iteh.ai/samples/83355/10bb39d36fc34caeb80ecd25347ddb0c/ISO-128-2-2022.pdf#page=12)

仅在项目确认采用 ISO 128-2:2022 §5.1 时，三档特宽、宽、窄关系按 4∶2∶1 检查，示例 1.00、0.50、0.25 mm。不得将该三档关系强制用作中国机械图两档设置。



## SOLIDWORKS 原生评审预设
使用 ISO 基础样式，文档单位 mm，幅面 A3，默认第一角，俯视图在下，右视图在左。此为项目选择，须以客户批准的投影、图签、修订和模板为准。不得宣称已验证标准全文。 SOLIDWORKS 无独立 EN 选项，ISO 基础样式仅作起点。保留 EN 标识、适用国家、采标号、修订与偏差清单，不借 ISO 默认值宣称欧洲合规。

不要执行旧版 CAD 命令。纯三维零件无视图排列，投影必须在原生工程图复核。长度在 API 中按米传递，角度按弧度，体积按立方米。英制工程的同一零件只转换显示单位，不缩放实体。

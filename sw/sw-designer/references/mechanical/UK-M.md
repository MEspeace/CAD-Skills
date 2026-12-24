# UK-M　英国 BS · 机械

## 依据与范围
- [BS 8888:2025](https://knowledge.bsigroup.com/products/technical-product-specification-and-documentation)
- [BS EN ISO 128-2:2022](https://knowledge.bsigroup.com/products/technical-product-documentation-tpd-general-principles-of-representation-basic-conventions-for-lines)
- [BS EN ISO 129-1:2019+A1:2021](https://knowledge.bsigroup.com/products/technical-product-documentation-tpd-presentation-of-dimensions-and-tolerances-general-principles)

## 工作步骤
机械预检需要 unit、scale、projection（first 或 third）、left_view（左视图放置位置 left 或 right）和 template。第一角时左视图在右，第三角时在左。核实投影符号，不按国籍默认。核查外形、中心距、孔数、剖面、基准、尺寸链与实测值。

合同引用 BS 8888 时先核版次及其规范性引用。审查基准、单位、投影符号及尺寸与技术说明的一致性。单独记录 drawing revision，避免旧模板沿用 BS 8888:2020 时被悄悄换版。

附加项目字段：gps_basis, revision。字段为本工具的防错设计，不等于标准逐条要求。


## 补充证据与版次辨析
- [ISO 128-2:2022 §5.1 公开预览](https://cdn.standards.iteh.ai/samples/83355/10bb39d36fc34caeb80ecd25347ddb0c/ISO-128-2-2022.pdf#page=12)

仅在项目确认采用 ISO 128-2:2022 §5.1 时，三档特宽、宽、窄关系按 4∶2∶1 检查，示例 1.00、0.50、0.25 mm。不得将该三档关系强制用作中国机械图两档设置。



## SOLIDWORKS 原生评审预设
使用 BS 基础样式，文档单位 mm，幅面 A3，默认第三角，俯视图在上，右视图在右。此为项目选择，须以客户批准的投影、图签、修订和模板为准。不得宣称已验证标准全文。

不要执行旧版 CAD 命令。纯三维零件无视图排列，投影必须在原生工程图复核。长度在 API 中按米传递，角度按弧度，体积按立方米。英制工程的同一零件只转换显示单位，不缩放实体。

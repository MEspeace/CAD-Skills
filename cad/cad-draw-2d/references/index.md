# 地区与专业规则卡 / Regional drawing cards

每张卡均有完整中英文版本。语言只切换说明，保留同一标准版次、项目字段、源单位和审查结论。M 为机械，A 为建筑。无适用配置时采用 CUSTOM 并提供依据，未知用 UNSET。撤销版、草案和未确认的采用情况仅供追溯。

Each profile has a Chinese and an English card. Switching language preserves standards, editions, project fields, units and review status. M denotes mechanical and A architectural. Use CUSTOM with an explicit basis or UNSET if unknown. Withdrawn editions, drafts and unverified national adoptions are for traceability only.

| 配置 / ID | 中文 | English | 状态 / Status |
|---|---|---|---|
| CN-M | [中国 · 机械](profiles/CN-M.md) | [China · Mechanical](profiles-en/CN-M.md) | 项目复核 / Project review |
| CN-A | [中国 · 建筑](profiles/CN-A.md) | [China · Architectural](profiles-en/CN-A.md) | 项目复核 / Project review |
| ISO-M | [国际 · 机械](profiles/ISO-M.md) | [International ISO · Mechanical](profiles-en/ISO-M.md) | 项目复核 / Project review |
| ISO-A | [国际 · 建筑](profiles/ISO-A.md) | [International ISO · Architectural](profiles-en/ISO-A.md) | 项目复核 / Project review |
| EN-M | [欧洲 EN · 机械](profiles/EN-M.md) | [European EN · Mechanical](profiles-en/EN-M.md) | 项目复核 / Project review |
| EN-A | [欧洲 EN · 建筑](profiles/EN-A.md) | [European EN · Architectural](profiles-en/EN-A.md) | 暂停正式签发 / Hold for issue |
| DE-M | [德国 DIN · 机械](profiles/DE-M.md) | [Germany DIN · Mechanical](profiles-en/DE-M.md) | 项目复核 / Project review |
| DE-A | [德国 DIN · 建筑](profiles/DE-A.md) | [Germany DIN · Architectural](profiles-en/DE-A.md) | 暂停正式签发 / Hold for issue |
| UK-M | [英国 BS · 机械](profiles/UK-M.md) | [United Kingdom BS · Mechanical](profiles-en/UK-M.md) | 项目复核 / Project review |
| UK-A | [英国 BS · 建筑](profiles/UK-A.md) | [United Kingdom BS · Architectural](profiles-en/UK-A.md) | 暂停正式签发 / Hold for issue |
| US-M | [美国 ASME · 机械](profiles/US-M.md) | [United States ASME · Mechanical](profiles-en/US-M.md) | 项目复核 / Project review |
| US-A | [美国 NCS · 建筑](profiles/US-A.md) | [United States NCS · Architectural](profiles-en/US-A.md) | 项目复核 / Project review |
| JP-M | [日本 JIS · 机械](profiles/JP-M.md) | [Japan JIS · Mechanical](profiles-en/JP-M.md) | 项目复核 / Project review |
| JP-A | [日本 JIS · 建筑](profiles/JP-A.md) | [Japan JIS · Architectural](profiles-en/JP-A.md) | 项目复核 / Project review |

可运行 `python scripts/project.py US-M --lang en` 查看英文索引。使用 --lang zh 切回中文。
Use --lang en or --lang zh with a profile code to select the card. Software checks cover only the fields and supported drawing entities described in the guides.

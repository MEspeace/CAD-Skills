# 来源和授权范围 / Attribution and scope

本项目由 [Delancy 的 cad-skills](https://github.com/delancy827/cad-skills) 衍生，保留上游的 [MIT 许可和版权声明](https://github.com/delancy827/cad-skills/blob/main/LICENSE)。本仓库的程序、项目说明和自制试件按 [MIT](LICENSE) 提供。第三方标准、文字、字体、商标和软件各自适用其原有条款。与软件厂商及标准发布机构没有从属或认证关系。

Derived from [Delancy's cad-skills](https://github.com/delancy827/cad-skills). The [upstream MIT notice](https://github.com/delancy827/cad-skills/blob/main/LICENSE) is retained. Code, project documentation and original fixtures are offered under [MIT](LICENSE). Third-party standards, texts, fonts, marks and software remain subject to their own terms. No vendor or standards-body endorsement is implied.

## 资料来源 / References

- [国家标准全文公开系统](https://openstd.samr.gov.cn/) · [全国标准信息公共服务平台](https://std.samr.gov.cn/) · [机械配套题录](cad-plan-2d/references/cn-catalog.json) · [地区索引](cad-plan-2d/references/catalog.json)
- 标准目录是版本快照，可能包含撤销和替代记录。仅提供独立编写的操作建议、编号和链接。原文的获得和使用按相应授权办理。The catalogs contain edition metadata, including obsolete entries for traceability. Confirm the applicable edition, contract and access rights separately.
- [ezdxf](https://github.com/mozman/ezdxf) · [Pillow](https://python-pillow.org/) · [NumPy](https://numpy.org/) · [Shapely](https://shapely.readthedocs.io/) · [CadQuery OCP](https://github.com/CadQuery/OCP) · [AutoCAD reference](https://help.autodesk.com/)
- 图片取自 [自制几何](examples/generate.py) 的实际绘图输出。软件包不捆绑第三方依赖、CAD 样本、字体和标准原文。Plot previews use [original fixtures](examples/generate.py). No dependency binaries, proprietary sample models, fonts or standards documents are bundled.

## 1.8 设计参考 / Design references

静态阅读了 [U-C4N / Autocad-MCP](https://github.com/U-C4N/Autocad-MCP/tree/1a8c3415a83bfdbfd491211fb30ffc43b16c291e) 与 [daobataotie / CAD-MCP](https://github.com/daobataotie/CAD-MCP/tree/daf7502951175e01aba9126a702400186ba2d4f9) 的工具发现、对象查询、变更跟踪及截图设计。此处使用独立实现。未引入上游服务程序或别名库。

These pinned repositories informed discovery, scoped state, query and screenshot design. Their implementations are not included. The local source bundle includes the matching ET 0.1 and TokenReview adapters developed alongside CAD Skills.

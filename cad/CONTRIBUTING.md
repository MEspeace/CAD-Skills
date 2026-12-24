# 参与开发 / Contributing

本项目的 AI 协作者包括 **Claude**（Anthropic）和 **Codex**（OpenAI），分别参与算法与图面复核、开发集成与测试。见[贡献说明](../README.md#contributors)。

AI assistance includes **Claude** for algorithm and visual review and **Codex** for implementation, integration and testing.

先阅读 [中文指南](README.md) 或 [English guide](README_EN.md)。在独立分支使用自己构造的几何与数值。修改制图规则时记录适用地区、专业、标准编号、版次、条款定位和一组正反例。两套技能的公共预检器和标准目录应保持一致。图形结果有变化时附上重新生成的脱敏预览。请区分输入检查、DXF 回读、AutoCAD 重开和工程审签。

Work on a separate branch with original fixtures only. For a rule change, include the profile, standard designation, edition, clause reference and positive and negative examples. Keep the preflight code and catalogs in sync across both skills. Regenerate relevant previews. Distinguish preflight, DXF readback, AutoCAD reopen and engineering approval.

运行以下离线检查。Run these checks in the advanced Python environment.

~~~text
python tools/check_package.py
python tests/test_cn.py
python tests/test_advanced.py
python tests/test_release.py
python tests/test_regions.py
python tests/smoke.py
~~~

实机复验见 [验收记录](docs/VERIFICATION.md)。See [verification](docs/VERIFICATION.md) for native tests. Only submit work you can share under the [license](LICENSE). 请勿提交未经授权的标准原文、字体、客户文件、软件安装包、DLL、日志或私有配置。

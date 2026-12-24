# 参与开发 / Contributing

本项目的 AI 协作者包括 **Claude**（Anthropic）和 **Codex**（OpenAI），分别参与算法与图面复核、开发集成与测试。见[贡献说明](../README.md#contributors)。

AI assistance includes **Claude** for algorithm and visual review and **Codex** for implementation, integration and testing.

先阅读 [中文指南](README.md) 或 [English guide](README_EN.md)。在独立分支使用自己构造的几何与数值。修改制图规则时记录适用地区、专业、标准编号、版次、条款定位和一组正反例。两套技能的公共预检器和标准目录应保持一致。图形结果有变化时附上重新生成的脱敏预览。请区分输入检查、DXF 回读、AutoCAD 重开和工程审签。

Work on a separate branch with original fixtures only. For a rule change, include the profile, standard designation, edition, clause reference and positive and negative examples. Keep the preflight code and catalogs in sync across both skills. Regenerate relevant previews. Distinguish preflight, DXF readback, AutoCAD reopen and engineering approval.

## 测试 / Testing

统一在仓库根目录用 pytest 收集两个测试目录。部分文件没有 `__main__`，直接运行可能没有执行任何用例。包检查和冒烟测试单独运行。

Run pytest from the repository root. The configuration includes both test directories and the three import paths. Some test modules have no standalone runner. Check the collected count and review the skip reasons. Run the package and smoke checks separately.

~~~sh
python -m pip install -r cad/requirements-advanced.txt pytest
python cad/tools/check_package.py
python cad/tests/smoke.py
python -m pytest tests cad/tests -rs
~~~

`python -m pytest` 也会读取根目录的 `pytest.ini`，自动收集两个目录。单独复验一个文件时使用 `python -m pytest tests/test_setup183.py`。记录通过、跳过和失败数。桌面软件实测单独记录。

For one module, use `python -m pytest tests/test_setup183.py`. Record passes, skips, failures and native application checks separately.

实机复验见 [验收记录](docs/VERIFICATION.md)。See [verification](docs/VERIFICATION.md) for native tests. Only submit work you can share under the [license](LICENSE). 请勿提交未经授权的标准原文、字体、客户文件、软件安装包、DLL、日志或私有配置。

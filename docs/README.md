# 文档索引 / Documentation

[中文首页](../README.md) · [English](../README_EN.md) · [六技能工作流 / Workflow](../SKILL.md) · [实测目录 / Reports](../reports/README.md)

| 要找什么 / Topic | 从这里开始 / Start here |
|---|---|
| 安装 / Installation | [Windows 一键安装](INSTALL.md) · [English guide](INSTALL_EN.md) · [两技能便携安装 / Portable setup](../cad/docs/SETUP.md) |
| 使用 / Usage | [任务输入 / Input](INPUT.md) · [国标 A3 法兰](FLANGE.md) · [A3 flange tutorial](FLANGE_EN.md) · [示例 / Examples](../examples/mechanical.txt) · [二维制图](../cad/README.md) · [Drafting](../cad/README_EN.md) · [SolidWorks](../sw/README.md) · [14 套规则卡 / Regional profiles](../cad/cad-plan-2d/references/index.md) |
| 审图 / Review | [工程 Token / Tokens](../shared/README.md) · [分区复审 / Review workflow](../cad/cad-draw-2d/references/review181.md) · [模型与投影核对 / Projection checks](../cad/cad-draw-2d/references/review182.md) · [修复副本 / Repair](../cad/docs/REPAIR.md) |
| 开发 / Development | [贡献与测试 / Testing](../cad/CONTRIBUTING.md) · [安装清单 / Payload](../setup183/files.txt) · [Studio 入口 / Entry point](../tools/studio.py) · [原生桥 / Native build](../native/build.ps1) |
| 历史 / History | [版本记录 / Changelog](../CHANGELOG.md) · [实测及限制 / Evidence and limits](../reports/README.md) · [旧版验证步骤 / Earlier runs](../cad/使用与验证.md) |

## 代码在哪里 / Code map

- **运行入口**　`Install.cmd` 安装，`Studio.ps1` 调用 [studio.py](../tools/studio.py)。[启动器](../setup183/launch.py)将 `shared`、`cad/cad-draw-2d/scripts`、`tools` 加入 Python 搜索路径。
- **六个技能**　[cad-plan-2d](../cad/cad-plan-2d/SKILL.md)、[cad-designer](../cad/cad-designer/SKILL.md)、[cad-draw-2d](../cad/cad-draw-2d/SKILL.md)、[cad-automation](../cad/cad-automation/SKILL.md)、[sw-designer](../sw/sw-designer/SKILL.md)、[solidworks-automation](../sw/solidworks-automation/SKILL.md)。两套可独立安装的二维技能分别保留自己的规则卡。
- **仍在使用**　`sw/v154` 及以后的版本目录含几何验证、特征树、装配与重建依赖。`tools/` 中还保留报告复跑工具和用途待确认的脚本。判断依赖要查看导入和调用路径。
- **测试**　`tests/` 覆盖套件工作流，`cad/tests/` 覆盖绘图包。按贡献指南运行两个目录。
- **历史代码**　源码仓库内的 `archive/README.md` 说明归档范围与复现方法。归档不会进入安装清单。

The active skills live under `cad/` and `sw/`. They share `shared/engtokens`. The launcher adds three import roots listed above. Keep the two portable rule sets and the versioned SolidWorks dependencies in place. Run both test directories. For historical runs, see `archive/README.md` in the source checkout and use the original tag.

# 历史代码 / Historical scripts

[中文首页](../README.md) · [English](../README_EN.md)

这里保存旧实验及其配套源文件。安装清单跳过整个 `archive/` 目录。脚本内部仍使用原来的目录关系，在新位置不保证运行。

| 目录 / Directory | 内容 / Contents |
|---|---|
| [sw](sw/) | SolidWorks 1.5.1、1.5.2、1.5.3 的 55 个文件 / 55 files from three earlier trials |
| [tools](tools/) | 68 个历史试验、出图核验和界面脚本 / 68 historical experiment, inspection and viewer files |

现用脚本在 [tools](../tools/) 和 [sw](../sw/)。部分文件名带旧版号，仍由主流程、测试或报告复跑步骤引用。报告和原始失败记录在 [reports](../reports/)。

To reproduce a historical run, open the [original tagged tree](https://github.com/MEspeace/CAD-Skills/tree/v1.8.3-preview) in a separate worktree. The archive retains the original content and relative paths inside each moved group. Old scripts may depend on their original working directory. They are excluded from installation.

```sh
git worktree add --detach ../cad-skills-repro v1.8.3-preview
```

复现时切到新工作树，按对应报告准备原始输入和环境。上面的命令只检出现有标签。

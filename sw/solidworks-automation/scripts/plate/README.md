# SOLIDWORKS 2025 四孔安装板

此目录是一份可独立编译的原生建模和验收样例。只生成四孔板，尺寸见 src/Verify.cs。七种出图预设见 editions.json。只在本次工作区的新目录副本中编译运行。交付的 SLDPRT 可以直接打开，不需要编译器或插件。

## 运行条件

Windows x64、已授权的 SOLIDWORKS 2025、本机 Interop DLL、.NET Framework 4.x 编译器和中文模板 gb_part.prtdot、gb_a3.drwdot。模板位于 ProgramData 下 SOLIDWORKS 的 2025 templates 目录。编译脚本默认使用本机 D 盘的安装目录，其他机器用 -Install 指定含两个 DLL 的文件夹。只复制运行需要的两个本机 DLL 到 run，不重新分发它们。

在独立工作副本执行以下 PowerShell 命令。只选国标时保留 CN-M，七版全跑时去掉 CN-M。已存在的输出目录会被拒绝，复验使用 --check。

```powershell
.\build.ps1
Set-Location -LiteralPath run
.\Native.exe Demo01 CN-M
.\Native.exe Demo01 --check CN-M
```

- 程序要求新进程、空文档、版本号 33。临时关闭输入尺寸弹窗及三视图自动缩放，并在 finally 恢复。在生成完成前请勿向该后台实例打开其他文档。
- 输出同名零件、原生工程图、重开后导出的 PDF 和 edits 下的改动副本。复验以原始参数为准，只打开和重建，不保存图纸或零件。运行失败以首个异常为准，先核查模板、警告码和引用。
- 建模以 mm 表示验收值，COM 传米。修改示例设计时需同步修改建模初始值、测试预期和布局，不能直接套用到任意零件。更换模板、语言、软件版本或调整视图后须重新核图。
- 文件用于设计审阅。没有材料、功能公差、表面处理或强度结论。标准选项、单位、投影和图幅属于验证范围，完整制图标准与企业图签需另行审查。

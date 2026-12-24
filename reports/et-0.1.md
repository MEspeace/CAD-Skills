# 2026-12-24 · 共享工程记录 ET 0.1

CAD 1.7.1 的 `mechanical171.py` 加 `--engineering-tokens 新目录`，按任务锁定数据核对并导出压缩记录。SolidWorks 新增 [只读提取器](../sw/solidworks-automation/scripts/engineering-tokens/ReadEt.cs) 与 [转换入口](../sw/solidworks-automation/scripts/engineering-tokens/capture.py)。设置 PYTHONPATH 指向独立 EngineeringTokens 目录即可使用。CAD 正常命令和已安装版未改。

七套 CAD 的 14 张图和 14 个模型经过独立回读后导出，84 个原生尺寸保留原单位读数、英文键和毫米规范值。美国版另从实际 DWG 再重开。四个已有原生零件、两个原生装配体只读采集，168 个原生尺寸。两套装配发生 32 号需要重建警告，在隔离会话内存重建成功，未覆盖源文件，进程正常退出。源文件前后摘要一致。活动配置以外、嵌套跨目录装配或其他版次的字体和标注适配需要独立复核。

工程记录只复原已提取字段。不得据此重建原始 CAD 历史或签发生产。未推送、未发布、未覆盖技能。

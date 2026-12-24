# 安全与资料保护 / Security and privacy

在新目录处理经过授权的副本。审查项目文件、来源和本机编译的插件。CAD、STEP 与第三方解析器都应保持更新。输出和日志可能包含用户名、路径、产品参数、图号和零件名，分享前先检查。离线运行前可使用本地 wheel 目录安装依赖。程序不会自动把图纸发送到模型服务，所用助手和宿主的文件上传设置需另行确认。

AutoCAD 高级路径在独立 Core Console 配置中加载本地 DLL，仅将当前临时目录下的专用 bin 目录加入本次可信路径，并在加载后恢复。保持 SECURELOAD 不变。不要使用陌生人提供的 --dll、AUTOCAD_CORE 或脚本。临时目录需位于本地盘且不含分号。请避免把第三方工程当作可信代码执行。

如发现安全问题，请优先使用仓库的私密漏洞报告功能（若已启用）。没有私密渠道时，通过公开 issue 仅请求安全联系方式。不要公开可利用细节或客户资料。

Use authorized copies and fresh output directories. Review input provenance and locally built code. Keep CAD and third-party geometry parsers updated. Inspect logs and outputs for usernames, paths, part names, design parameters and identifiers before sharing. Local wheels support offline setup. The drafting scripts do not send drawings to model services. Check any separate assistant or host upload settings.

The native bridge uses a separate Core Console profile. It temporarily trusts only the dedicated bin directory in its temporary workspace, restores the previous value after loading and leaves SECURELOAD unchanged. Only use locally compiled code and a verified AutoCAD installation. Keep TEMP on a local drive without semicolons. Treat project data as untrusted.

Use private vulnerability reporting when available. Otherwise request a private contact in an issue without including exploit details or private data.

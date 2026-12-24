# CAD Skills 1.8.0 本地检查点和回滚

## 外部项目拆解

仅静态阅读本地固定提交。两份 LICENSE 均为 MIT。新模块用 Python 标准库独立实现，未执行外部项目或搬入其源码。

| 机制 | 原项目做法 | 本地采用方式 |
| --- | --- | --- |
| 快照与来源 | U-C4N 的 [DXF 检查点](https://github.com/U-C4N/Autocad-MCP/blob/1a8c3415a83bfdbfd491211fb30ffc43b16c291e/backends/checkpoints.py)用压缩文件、摘要、来源链管理历史。[COM 导出](https://github.com/U-C4N/Autocad-MCP/blob/1a8c3415a83bfdbfd491211fb30ffc43b16c291e/backends/com_checkpoints.py)避免用另存为改变活动图名，恢复时也区分打开副本与原位替换。 | DWG、PDF、DXF、测量记录和附属文件整体封存。失败副本不指向当前结果。 |
| 目标文档 | [活动图保护](https://github.com/U-C4N/Autocad-MCP/blob/1a8c3415a83bfdbfd491211fb30ffc43b16c291e/backends/document_guard.py)区分名称、路径与同一会话内的文档身份。daobataotie 的 [打开图纸](https://github.com/daobataotie/CAD-MCP/blob/daf7502951175e01aba9126a702400186ba2d4f9/src/cad_controller.py#L1468)有退回活动文档的分支。 | 检查点只处理已导出的具体路径和指定修订，不访问当前窗口，不自动切换或关闭任何图。调用方仍须绑定原生文档并确认读回目标。 |
| 重入与日志 | [操作记录](https://github.com/U-C4N/Autocad-MCP/blob/1a8c3415a83bfdbfd491211fb30ffc43b16c291e/backends/operations.py)与 [SQLite 日志](https://github.com/U-C4N/Autocad-MCP/blob/1a8c3415a83bfdbfd491211fb30ffc43b16c291e/backends/journal_store.py)区分开始、结束及未知结果，识别重复请求。 | 写入前记录唯一事务。失败写失败记录，提交由 HEAD 所指的历次修订链证明。孤立版本不回放。相同旧修订不可再次写入。没有实现跨请求结果缓存。 |
| 原子性 | [原子写入](https://github.com/U-C4N/Autocad-MCP/blob/1a8c3415a83bfdbfd491211fb30ffc43b16c291e/backends/atomic_write.py)先写同目录临时文件、校验再替换，另有特殊场景的原位写入路径。 | 仅替换同目录的小指针。实体包只增不改。拒绝软链接、目录联接、硬链接与非普通文件。 |
| CAD 忙碌 | [消息过滤器](https://github.com/U-C4N/Autocad-MCP/blob/1a8c3415a83bfdbfd491211fb30ffc43b16c291e/backends/message_filter.py)区分可再试的 COM 拒绝，[超时隔离](https://github.com/U-C4N/Autocad-MCP/blob/1a8c3415a83bfdbfd491211fb30ffc43b16c291e/backends/quarantine.py)处理仍可能执行的任务。另一项目的 [COM 重试](https://github.com/daobataotie/CAD-MCP/blob/daf7502951175e01aba9126a702400186ba2d4f9/src/cad_controller.py#L77)默认最多尝试 20 次、间隔 0.5 秒，[执行线程](https://github.com/daobataotie/CAD-MCP/blob/daf7502951175e01aba9126a702400186ba2d4f9/src/cad_controller.py#L159)负责串行 COM 调用，[撤销重做](https://github.com/daobataotie/CAD-MCP/blob/daf7502951175e01aba9126a702400186ba2d4f9/src/cad_controller.py#L1401)通过命令及等待触发。 | 写锁冲突立即返回 BUSY。仅文件指针遇到 Windows 短暂共享冲突时有限重试。建图及验证回调各最多执行一次。超时不能认定命令无副作用，必须另行完成读回核对。 |

## 接口及审计

- `init(root, source)` 将已有目录的文件内容和空目录复制到 `root/.history180/data` 下。要求根目录的 `sheet.dwg`、`sheet.pdf`、`readback.dxf`、`measured.json` 均存在且非空。若 source 与 root 相同，排除历史目录。初始化完成为 READY，原件仍在原处。
- `status(root)` 返回当前 revision、snapshot 和可回滚的 rollback 修订。引用和每个文件均经过 SHA-256 复算。`current(root)` 返回已验证目录，调用方按只读使用。损坏时前者返回 HOLD，后者抛出异常。
- `transact(root, expected, reason, build, verify)` 只接受本机预置 Python 回调。build 收到独立原件副本与空目录，必须返回字典。verify 对新目录只读核对，返回 REVIEW 和布尔值 approved=false。evidence 需含 dwg、pdf、readback 的完整小写 SHA-256 及正整数 checks。measured 摘要如传入也必须相符。全部文件再核一遍后才切换 HEAD。状态 REVIEW 只表示留待审阅。
- `rollback(root, expected)` 仅恢复上一个快照，成功返回 ROLLED_BACK。每次回滚产生新修订，即使回到先前的同一份内容，旧客户端仍须刷新。parent 指向可回退的上一版本，previous 保留操作链。
- 失败返回 HOLD 和原因。锁冲突及无法确认当前修订时 revision 可为空。没有提交的操作不改变 HEAD。异常退出可能留下 work 下的副本和未引用的文件，应保留至人工确认。所有字典状态始终为 approved=false。

## 验证和边界

在 MechanicalStudio 目录使用已有 CAD142 虚拟环境运行 `python -B -m unittest discover -s tests -p test_checkpoint180.py -v`。Windows 下 21 项全部通过，无跳过。覆盖跨进程和线程竞争、错版与连续回退、原件保护、输出缺失及伪造回执、验证时改图、预提交中断、指针切换失败、损坏与 NTFS 硬链接及目录联接。普通符号链接创建权限受限时使用真实目录联接测试重解析点。

测试使用临时合成文件，只验证事务和文件一致性。图形语义、真实 AutoCAD 保存及重开由上层程序独立校核。该实现依赖本地文件系统的锁及同卷原子替换，不承诺断电后硬件持久性、恶意本机代码隔离、保留 ACL 和附加数据流，或自动清理历史占用。不可让远端传入任意回调或路径。

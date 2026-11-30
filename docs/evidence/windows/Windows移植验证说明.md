# Windows / WSL2 移植验证说明

本说明只记录 2026-11-24 这次移植的证据。原 V2.2 课程报告仍表示其原有 Mac 测试范围，不能作为 Windows 验收记录。

## 交付内容与方式

本包是 Windows x64 电脑通过 WSL2 / Ubuntu 24.04 运行的完整源码与预构建应用。浏览器位于 Windows；Java 应用、私有 MySQL、五个 FISCO 节点、Fabric 网络和扫描工具位于 Linux 用户目录。它不是 Windows 原生 EXE，也不是免联网的离线安装包。

前端和 Java 业务 JAR 沿用原版；新增 Windows 安装、启动、停止、诊断入口，以及 Linux 依赖安装与校验。源码、Solidity 合约、Go 链码、官方赛题 PDF、设计书、需求文档、设计与实现报告、测试报告和架构图均保留。原 Mac 工程未修改。

## 实际环境

- 主机：Apple Silicon Mac。
- 运行验证：QEMU TCG 模拟 x86_64，Ubuntu 24.04，4 个虚拟 CPU，6 GiB 内存；不是 Windows 或 WSL2 宿主机。
- Windows 脚本检查：macOS 上的 PowerShell 7.4.7，配合模拟的 wsl.exe 检查参数、分支和错误返回；没有运行 Windows PowerShell 5.1。
- 工具：Fabric 3.1.5、FISCO BCOS 3.16.4、MySQL 8.4.13、Syft 1.57.2、Grype 0.122.1。官方 Linux 包摘要及文件摘要固定在 tools/linux-amd64-manifest.json。
- 测试模拟器的启动等待系数设为 5。应用第二次启动另用 JAVA_TOOL_OPTIONS=-XX:TieredStopAtLevel=1 复核。该选项没有写成发行包默认配置；不报告 Windows 性能成绩。

## 已取得的结果

| 检查 | 实际结果 | 证据 |
| --- | --- | --- |
| 安装器完整性与数据保留 | 8 项通过；先在 Mac 文件系统检查，再在 Ubuntu 文件系统重跑同 8 项 | installer-launcher-tests.txt、linux-installer-tests.txt |
| Windows 入口控制流程 | 8 项通过，覆盖四种控制动作、失败处理、中文路径和 Windows CRLF 管道传输；使用模拟 WSL，换行用例实际调用 Bash | installer-launcher-tests.json |
| 文件编码与 Python 语法 | Windows CMD 使用 CRLF；PowerShell 使用 UTF-8 BOM；脚本语法检查通过 | 源文件及交付清单 |
| Go 应用移植 | 身份链码与 Gateway 重新编译为 Linux amd64 ELF；摘要校验通过 | fabric/bin/SHA256SUMS |
| Linux 工具启动 | Java、私有 MySQL、Fabric peer、Syft、Grype 的版本命令成功退出 | linux-environment.json |
| 私有数据库 | 新数据库成功初始化，应用四份数据库迁移成功执行 | linux-first-attempt.json |
| FISCO 与 Fabric 基础启动 | 五个 FISCO 节点打开 RPC 端口；Fabric 五排序节点、两组织 Peer 启动，身份链码完成部署 | linux-first-attempt.json |
| 复核中的真实业务接口 | 应用和四份 FISCO 合约启动成功；管理员初始化、两类账号链上确认、真实概览读取、软件 DID 双链确认已通过 | linux-functional.json、linux-overview.json |
| 首页与静态资源 | Linux HTTP 首页、JS 和 CSS 返回 200；未进行 Windows 浏览器视觉验收 | linux-runtime-result.json |
| 完整业务联调 | 首轮在 FISCO 合约提交阶段出现读取超时；独立 CLI 的 Syft 步骤超过 120 秒。复核时基本业务通过，但首次漏洞库同步未完成并进入第 2 次重试，扫描到核验的流程未完成 | linux-first-attempt.json、linux-runtime-result.json |
| 停止服务 | 在漏洞库后台任务仍运行时停止，网页、MySQL、两条链和下载进程均退出，数据库和账本文件保留；没有据此宣称业务数据重启验收通过 | linux-stop.json |
| Windows 实机与 WSL 宿主集成 | 未测试；需在同学的真实电脑上运行安装入口及业务流程 | 不以模拟 WSL 的入口测试代替 |

安装与入口测试的 8 项安装器检查加 8 项入口检查，一共是 **16 个不同的检查项**；Linux 重跑的 8 项不再累加成新的不同用例。业务接口结果另列。后台节点启动和数据库迁移成功，也不代表扫描、审核、发布、核验的完整业务流程已经通过。

## 修正的问题

1. 移除运行和命令行脚本中的 Homebrew、Mac Java 和 Mac MySQL 路径，改用 Ubuntu Java 21 与项目私有 MySQL。
2. 使用固定版本的 Linux x64 官方程序，并重新编译 Go 链码和 Gateway；不把 Mac 可执行程序放入 Windows 运行路径。
3. Ubuntu 24.04 提供的 libaio 库名与 MySQL 发行包期望的名称不同。在项目 tools/compat 内建立兼容链接，并仅为本项目 MySQL 设置库路径；没有改系统库。
4. 本机 HTTP 就绪检查绕过代理，避免把代理返回的其他服务误判为当前应用就绪。安装与启动失败均返回失败状态。
5. 启动有进程归属检查与互斥锁；安装器校验文件、阻止路径越界、保留同版本运行数据，并拒绝覆盖其他目录或版本。
6. Windows CMD 行尾、PowerShell 编码、中文与空格路径参数、WSL1 拒绝提示、失败返回等已纳入检查。向 WSL 传送控制脚本时额外保留 LF，避免 Windows 管道追加的 CRLF 混入最后的动作参数；用真实 Bash 消费模拟 Windows 换行的输入进行验证。
7. 停止时对本项目 Java 进程及其分析、下载子进程发送终止信号；多节点关闭使用共同等待期限，避免只关闭网页而留下后台任务。没有停止其他项目或其他用户的服务。

## 尚不能宣称的结果

当前没有 Windows 10/11 实机的首次安装、浏览器自动打开、WSL 本机端口转发和完整业务闭环通过记录。QEMU 里出现的超时是实际观察到的结果；模拟速度慢是可能影响因素，不能据此保证相同问题在 Windows 上一定不会出现。

tests/windows_smoke.py 提供新安装环境中的账号、身份、扫描、下载、审核、发布、篡改拒绝和身份生命周期检查。本次只完成该脚本前 4 项，linux-functional.json 明确记录 completed=false；随后在漏洞库重试阶段结束这轮模拟测试。tests/windows_restart.py 提供完成完整流程后的停机、重启与历史文件核验检查，本次未执行该项。脚本的存在不等于已经全部执行通过。

本次也没有重跑原项目的全部 Java 测试、通用 DID 互操作测试、真实性能基准、大规模容量测试、多电脑故障恢复或生产安全审计。

## 同学首次实机确认

先按根目录 Windows使用说明.txt 完成安装，启动后创建自己的管理员。等漏洞库准备完成后，依次完成：登记 Node.js 软件、上传 tests/fixtures/node-sample.zip、查看组件与漏洞结果、新建同组织审核账号、切换审核、原所有者发布、上传原文件核验。再停止并重新启动，确认原账号和软件记录保留。

遇到问题请运行 04-diagnose.cmd，提供失败步骤和诊断文字即可；不要发送 runtime 中的数据库、账号密码文件或私钥。

完整 ZIP 采用逐文件 SHA-256 清单和 ZIP CRC 检查。运行数据库、私钥、真实密码、节点运行目录、依赖缓存不纳入交付；这不等同于正式安全审计。

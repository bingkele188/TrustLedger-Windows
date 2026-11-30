# 链证 Windows / WSL2 发行包

这是原链证双链课程项目的 Windows 运行包，业务功能和前端沿用现有实现。Fabric 管理软件数字身份；FISCO BCOS 管理扫描证据、审核、签名发布和撤销。浏览器访问 http://localhost:4192/ 。

**验证状态：这是 Windows / WSL2 适配试运行包。** 安装与入口的 16 项检查通过；在 Mac 上的 Linux x64 模拟环境中，已验证应用启动、账号、双链身份登记和停止服务。完整扫描、审核、发布和核验流程尚未完成，也没有 Windows 实机验收结果。请先在同学的电脑上按下面步骤试运行，再用于课堂演示。详细结果见 [Windows 移植验证说明](docs/evidence/windows/Windows移植验证说明.md)。

## 适用电脑

- Windows 11，或支持 WSL2 的 Windows 10（版本 2004 / 内部版本 19041 以上）。
- Intel / AMD 的 x64 处理器。本包不包含 ARM Windows 程序。
- WSL2 中安装 Ubuntu 24.04；建议物理内存 16 GB 以上，至少为项目与漏洞库预留 25 GiB 可用空间。
- 首次安装需要联网下载官方工具、Ubuntu 依赖和漏洞库。Windows 安装 WSL 时需要管理员权限；日常运行使用 Ubuntu 普通用户。

运行方式是 Windows 浏览器配合 WSL2 Linux 服务；不是原生 Windows EXE，也不要求安装 Docker Desktop。Windows/WSL2 的宿主集成验收范围以 `docs/evidence/windows/` 的验证记录为准；Mac 历史报告不等于 Windows 已验收。

## 第一次使用

1. 将 ZIP 完整解压，不要在压缩软件内部双击脚本。
2. 以管理员身份打开 Windows PowerShell，运行 `wsl --install -d Ubuntu-24.04`。按提示重启 Windows。
3. 从开始菜单打开 Ubuntu-24.04，创建自己的 Linux 用户名与密码。密码输入不显示字符，这是正常现象。用 `wsl -l -v` 确认 Ubuntu-24.04 的 VERSION 是 2；如为 1，运行 `wsl --set-version Ubuntu-24.04 2`。
4. 回到解压目录，双击 **01-install.cmd**。它校验交付文件，把源码安装到 `~/trustledger-windows`，安装 Java 21 及必要系统库，然后下载并校验 Linux 版 Fabric、FISCO、Syft、Grype 与项目私有 MySQL。已有同版本安装不会覆盖账号、账本和源码。
5. 双击 **02-start.cmd**。就绪后自动打开浏览器。第一次进入时创建自己的管理员，并保存密码。
6. 等待“漏洞情报”中的漏洞库导入完成后，再开始上传扫描。首次下载和导入可能较久。
7. 使用完毕，双击 **03-stop.cmd**。出现问题时运行 **04-diagnose.cmd**，查看具体服务及日志位置。

所有应用服务在 WSL 中绑定本机回环地址。源码包不包含原电脑的数据库、真实账号密码、私钥或节点运行数据。每位同学首次安装得到自己的账号和本地账本；彼此不是自动接入同一条链。

## 四个入口

| 文件 | 用途 |
| --- | --- |
| `01-install.cmd` | 校验与安装；首次使用运行 |
| `02-start.cmd` | 启动私有 MySQL、五个 FISCO 节点、Fabric 网络与网页服务 |
| `03-stop.cmd` | 仅停止本项目记录并通过归属检查的进程，保留全部数据 |
| `04-diagnose.cmd` | 显示 Linux 环境、端口和日志末尾 |

Windows 包中的 `windows/manage.ps1` 使用当前进程的执行策略参数，不永久改变电脑的 PowerShell 执行策略。它不修改系统防火墙、不设置公网监听、不重置其他 WSL 发行版。

## 数据、源码和更新

实际运行目录是 Ubuntu 中的 `~/trustledger-windows`，运行数据在其 `runtime` 子目录。Windows 可通过资源管理器输入 `\\wsl.localhost\Ubuntu-24.04\home\你的Ubuntu用户名\trustledger-windows` 查看。请在 Linux 文件系统中编译与运行；不从 `/mnt/c` 等 Windows 挂载目录启动数据库和链节点。

关闭浏览器不会停掉后台服务；请使用停止入口。重新启动后使用自己创建的账号，原软件、身份和账本保留。不要删除 runtime、不要注销 Ubuntu 发行版来解决登录问题。

再次运行同一份安装包只准备缺失的环境，不覆盖安装目录。不同版本会拒绝覆盖，避免丢失同学的改动或账本。升级前应先停止服务并备份，再按版本迁移说明处理。

## 课堂操作顺序

登记软件并创建身份 → 上传 ZIP → 查看组件、SPDX/CDX 和漏洞结果 → 换同组织审核账号审批 → 原所有者签名发布 → 上传原文件核验。管理员也不能审核自己的分析，需要另建 REVIEWER 账号。

包内 `tests/fixtures/node-sample.zip` 和 `java-sample.zip` 可作小样例。文件核验通过表示内容、签名与链上证据一致，不表示软件不存在漏洞。旧自动化测试会故意停用身份，不应把这些历史测试记录当作仍然有效的演示数据。

## 源码构建

运行预构建包只需安装器准备的运行环境。修改源码并重新构建时，还需要 Java 21 JDK、Maven 3.9+、Node.js 22+ 和 Go 1.26.4+。请在 Ubuntu 内安装构建工具，再执行：

```bash
cd ~/trustledger-windows
bash scripts/build.sh
```

构建会重新编译 Go 程序、Solidity 合约、Vue 前端和 Java 应用，并运行默认 Java 测试。修改源码后交付清单不再匹配原始版本，这是正常现象；不要重新运行旧包的文件覆盖流程。

## 文档与证据

- `docs/reference/A13官方题干原文.pdf`：原赛题。
- `docs/course/链证_架构设计与赛题实现核查报告_V2.2.docx`：业务架构、赛题映射、开源归属与原 Mac 测试结果。
- `docs/architecture/`：详细架构图与可编辑图纸。
- `docs/evidence/windows/`：本次 Windows/WSL2 移植的检查与 Linux 验证记录。
- `docs/reference/Mac版运行说明_历史.md`：保留的 Mac 说明，不适用于本包的安装步骤。
- `NOTICE.md`：项目代码、参考设计和开源工具的来源边界。

固定版本：Fabric 3.1.5、FISCO BCOS 3.16.4、Syft 1.57.2、Grype 0.122.1、MySQL 8.4.13；下载地址与 SHA-256 在 `tools/linux-amd64-manifest.json`。不会借用 Windows 或 Ubuntu 中已有的 MySQL 数据目录。

官方环境参考：[Microsoft WSL](https://learn.microsoft.com/windows/wsl/install)、[Fabric Windows 前置环境](https://hyperledger-fabric.readthedocs.io/en/latest/prereqs.html#windows)、[MySQL Linux 二进制安装](https://dev.mysql.com/doc/refman/8.4/en/binary-installation.html)。这些官方说明提供适配依据，不能替代本项目的实际测试。

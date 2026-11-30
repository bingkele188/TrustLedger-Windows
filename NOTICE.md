# 来源与实现边界

本工程是本科课程的本机实现。业务模型、Spring Boot 模块、Vue 页面、四份业务合约、数据库迁移、任务与事件恢复、CLI、测试和课程文档由本项目编写与整合。底层区块链、密码算法、组件识别、漏洞情报和 UI 库属于开源依赖，不能作为学生原创算法或原创数据库宣称。

## 商城项目

用户提供的 DonghuaOnlineShoppingSystem.zip 用于理解账户、会话、实体关系、上传及管理流程。没有将其中 Java、Servlet 或 JSP 源文件复制到本项目；没有迁入购物车或订单。V2 使用 Spring Boot、MyBatis 和 MySQL，并依据实际业务重新划分模块。商城 ZIP 不随交付包分发。

## 真实源码研究

| 来源 | 实际执行 | 借鉴到本项目的部分 |
| --- | --- | --- |
| Dependency-Track a718baca，5.3.0-SNAPSHOT | 原始 LocalFileStorageTest 15项和 RetryPolicyTest 13项 | 适配器边界、文件摘要、任务租约、条件写回、统一错误；MySQL实现重新编写 |
| GUAC af8abdb5 | 三个原始测试包，21个顶层测试，含子测试287条通过事件 | 包、文件、依赖和发现项分开；保留文档引用，按分析批次隔离 |
| FISCO Java SDK 3.7.0，78b4588f | 编译原始主源码，四个密码测试类31项 | SDK签名、密钥、合约调用与回执API |
| WeIdentity 3.1.0-rc.1，811c1770 | 三个原始测试文件7项离线测试 | 从可信DID历史解析验签密钥、身份生命周期和凭证验证职责分离 |

没有启动完整 Dependency-Track 或 GUAC 服务。WeIdentity 并未作为本项目运行依赖；其离线测试把不可取得的 SDK 2.9.3-SNAPSHOT 固定为正式2.9.3，并使用隔离构建入口。上述源码模式通过本项目自己的真实链、数据库和HTTP测试继续验证，不能把上游通过数替代本项目通过数。固定提交、命令、适配与限制见 docs/evidence/upstream。

## 运行依赖与改编

- FISCO BCOS 3.16.4 / Java SDK 3.7.0：节点及离线ABI、交易签名、密码基础能力，Apache-2.0。V2.2由本项目FiscoRpc实现JDK HTTPS双向TLS与节点证书固定；不再创建SDK原生网络客户端。
- Syft 1.57.2 / Grype 0.122.1：标准清单和漏洞匹配。漏洞数据来自公开源，目录数量不是原创工作量。
- `tools/build_chain_local.sh` 改编自 FISCO 官方脚本：本机端口绑定、系统OpenSSL以及不启用链级auth_check时的初始化适配。应用权限由业务合约校验。
- `scripts/export_catalog.py` 是本项目编写的只读Grype目录适配器，保留同来源同编号的多个变体；不是伪称存在的Grype全库导出命令。
- Solidity、MySQL、Java、Vue、ECharts、Lucide 等依赖见 pom.xml 与锁文件；相应许可证随上游包保留。
- 官方 SPDX 2.3 Schema 按上游 CC-BY-3.0 保留归属；CycloneDX Schema 为Apache-2.0；副本、摘要和许可证随包保留。
- 测试JAR仅用于静态分析，原始LICENSE和NOTICE保留在JAR内；具体来源可由清单中的Maven坐标追溯。

## 前端设计

早期界面参考 VoltAgent/awesome-design-md 的 Supabase 设计规范，原规范在 docs/DESIGN.reference.md，MIT许可在 licenses/AwesomeDesign-MIT.txt。2026-11-23改版重新设计为浅色导航、深蓝控制台、双链概览及统一表格弹窗，保留业务组件逻辑；布局、样式、交互和几何装饰由本项目编写，没有复制第三方模板页面。用户所称buildwebapps未在本机技能或插件目录找到，经用户选择使用现有网页构建流程继续，不能宣称已调用buildwebapps。九个业务页面和登录页仍为本项目实现。

## 安全和归属

密码使用 BCrypt，托管签名密钥使用 AES-GCM，主密钥仅存本机运行目录。源码包不包含真实账户密码、私钥、节点私钥或运行数据库；私有冷备份含恢复所需秘密，应由本机所有者保存。固定官方下载与摘要校验不等于发布方签名认证；FISCO归档摘要是从官方release下载后固定的值。

## 本次Fabric实现与测试数据

参考官方[Fabric nano-bash示例](https://github.com/hyperledger/fabric-samples/tree/main/test-network-nano-bash)的原生进程、MSP、TLS和通道生命周期流程，以及官方[Go Gateway示例](https://github.com/hyperledger/fabric-samples/tree/main/asset-transfer-basic/application-gateway-go)的连接、背书与提交API。五排序节点配置、Go身份链码、每用户客户端证书、双链协调、旧身份迁移和测试为本工程编写。未把官方资产转移业务作为自有身份链码。Fabric、chaincode-go、fabric-gateway为Apache-2.0依赖；固定版本和摘要保存在fabric/go.mod、go.sum及tools/fabric-manifest.json。

真实性能样本的原始URL、版本、字节数、文件数量与SHA256见tests/real-projects/manifest.json。Maven及Ant为官方完整二进制发行包；Juice Shop和NodeBB为官方标签源码，另附由原package manifest解析的固定依赖锁文件。NodeBB根package.json来自原install/package.json，解析时禁止安装脚本，未运行应用。依赖补齐与原始源码明确区分，原LICENSE保留在归档中。小ZIP测试不能替代本次真实输入验收。

## V2.2 DID互操作与通信修复

本项目编写DID方法驱动、HTTP绑定、公钥表示兼容、历史版本解析和用途受限的控制证明。DIF did-resolver 6.0.0与did-jwt 9.0.3（Apache-2.0）分别提供通用解析框架及独立签名验证；jsonld 9.0.0（BSD-3-Clause）提供JSON-LD算法。具体版本由integrations/did-resolver/package-lock.json固定。实际公开源见该目录README；不把上游密码算法和标准断言计为自研。

W3C did-test-suite固定提交939b31d07d5b1699340ac0702ec0fa46ffcdef0a，测试脚本按原仓库许可证获取并运行，未修改断言。只注入真实接口捕获的夹具，不部署或打包历史测试服务器。JSON-LD上下文副本的URL与摘要见contexts/manifest.json，原资源归W3C及相关工作组；标准测试结果不代表W3C认证。

FISCO通信接口参考官方3.x JSON-RPC文档 https://github.com/FISCO-BCOS/FISCO-BCOS-DOC/blob/release-3/3.x/zh_CN/docs/develop/api.md ，离线交易签名使用Java SDK 3.7.0原有TransactionBuilderJniObj。本次修复移除应用中的原生TLS/RPC调用路径，没有修改或冒领上游C++内存缺陷修复。

## Windows / WSL2 发行包

Windows 入口、Linux 安装器、依赖清单与校验、私有 MySQL 运行配置及移植测试由本项目编写。它们沿用现有双链业务，未重新编写或冒领 Fabric、FISCO、Syft、Grype 和 MySQL 引擎。本包提供 Linux x86-64 程序，通过 WSL2 / Ubuntu 24.04 运行；不是原生 Windows EXE。

Go 身份链码与 Gateway 从现有源码交叉编译为 Linux amd64（CGO_ENABLED=0）；Fabric、FISCO、Syft、Grype 使用固定版本的官方 Linux 发行包。MySQL 使用官方 8.4.13 minimal Linux 发行包，在项目目录独立初始化；Ubuntu 24.04 的 libaio 名称兼容链接仅存在于项目目录。运行库与工具来源、逐文件 SHA-256 见 tools/linux-amd64-manifest.json。MySQL 归档摘要来自官方下载后计算和固定，不宣称已经验证发布方签名。

原有课程报告与 V2.2 证据保留其原 Mac 测试范围。Windows 移植的实际检查、Linux x64 测试和未在 Windows 宿主机验证的部分另见 docs/evidence/windows，不以历史结果替代新平台验收。

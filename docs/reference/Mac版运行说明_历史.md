# 链证 TrustLedger V2 双链修正版

基于 Hyperledger Fabric 与 FISCO BCOS 的软件可信标识与供应链证据管理系统。本科课程本机应用，依据2025年第十六届中国大学生服务外包创新创业大赛A13题目进行课程化实现。

2026-11-23更新：Fabric负责身份，FISCO负责存证与发布。当前架构、赛题逐项实现和商城借鉴边界见 `docs/course/链证_架构设计与赛题实现核查报告_V2.2.docx`，配套五页双链图纸在 `docs/architecture/链证_详细系统架构与关键流程_V2.2_双链.drawio`。双链初版的历史性能与流程记录保留于 `docs/course/链证_双链实现与验收补充报告_20261123.docx`。原V2.0四份课程文档与单链图纸保留为历史基线；涉及双链架构、当前界面和已知限制，以V2.2核查报告及原始证据为准。

**从这里开始：双击 `启动链证.command`，浏览器打开 http://127.0.0.1:4192/ 。**

2026-11-23 界面改版：采用浅色分组导航与深蓝控制台主题，重新组织工作台、登录页和通用表格/弹窗。新增快捷导航（⌘K / Ctrl+K）、软件生态筛选、分析状态与名称筛选；首页同时展示Fabric身份链和FISCO证据链的实际状态。原账号和账本继续使用。此次验证记录见 `docs/evidence/ui-redesign-qa.json`，构建字节核对见 `docs/evidence/ui-redesign-build.json`；早先测试文件保留其原版本信息。

当前电脑已有真实链和演示数据。源代码交付包不含这些运行数据及密码；解压到新目录后会初始化自己的网络与账号。旧版 `应用` 目录保持原样。

运行修复更新（2026-11-23）：已移除发生BIO_write崩溃的SDK原生网络入口，改用JDK HTTPS双向TLS、固定节点证书及每次完整握手，保留SDK离线编码签名。修复后8线程连续600.1秒，55,147次读取成功、0失败；业务发布、恢复及真实项目性能复测通过。首次HTTPS试跑的会话复用失败记录保留，原因及修复见 `docs/evidence/fisco-sdk-fix.json`。这是项目通信路径的修复，不是上游C++补丁或无限期稳定性保证。

## 已交付的核心流程

登记软件与身份 → 上传ZIP或SBOM → 真实组件识别和漏洞匹配 → 证据上链 → 同组织独立审核 → 所有者签名发布 → 原文件核验、历史查询或撤销。

- Fabric 3.1.5：5个Raft排序节点、2个组织各1个记账节点，双方背书。
- FISCO BCOS 3.16.4：5个PBFT验证节点、4份业务合约；身份合约保留为Fabric同步镜像。
- 两链均确认后才更新身份状态；部分提交保留待确认任务，以相同操作编号核查和补交。
- DID创建、文档更新、解析、历史修订、密钥轮换和停用。
- Java与Node.js静态分析，SPDX2.3与CycloneDX1.7输出，导入兼容CDX1.6。
- 官方Schema校验；固定漏洞库快照；组件、依赖、漏洞和文件分别记录。
- MySQL持久任务、租约及代次隔离，事务命令、未知结果核查和事件回补。
- 四角色与组织隔离；BCrypt密码、CSRF、AES-GCM密钥托管；禁止管理员自审。
- Vue九个业务页面；身份、SBOM、扫描三类CLI；证据导出和冷备份恢复。

## 文档与代码导航

| 文件或目录 | 内容 |
| --- | --- |
| `docs/course/链证_架构设计与赛题实现核查报告_V2.2.docx` | 当前双链架构图、15项赛题要求对照、实现机制、性能证据、商城及开源归属 |
| `docs/course/链证_项目设计书_V2.0.docx` | 意义、目标、设计决策、工作内容 |
| `docs/course/链证_需求规格说明书_V2.0.docx` | 角色、用例、30项功能、非功能与范围差异 |
| `docs/course/链证_设计与实现报告_V2.0.docx` | 模块、数据库、合约、接口和部署 |
| `docs/course/链证_项目测试报告_V2.0.docx` | 实测方法、结果、性能和限制 |
| `docs/architecture/` | 当前5页双链可编辑图纸及高清PNG；原4页单链图纸保留为基线 |
| `docs/api/openapi.json` | 35条路径、39个操作的OpenAPI定义 |
| `docs/演示与维护指南.md` | 课堂演示顺序、常见问题、备份 |
| `docs/evidence/` | 可复核测试结果与上游验证证据 |
| `NOTICE.md` | 自行实现、借鉴、依赖和商城代码边界 |
| `frontend/src/` | Vue页面和交互组件 |
| `src/main/java/cn/trustledger/` | 8个业务模块及platform基础设施 |
| `contracts/` | 四份业务合约和共用约束 |
| `src/main/resources/db/migration/` | V1至V4数据库迁移 |
| `release/` | 可运行JAR及SHA256SUMS |

## 安装与启动

已验证环境：Apple M5、16GiB内存、macOS26.6.2。此启动包固定为Apple芯片Mac；Intel Mac、Windows和Linux需要适配原生工具，尚未验收。建议为漏洞库、数据库和一次完整备份预留25GB空间，此数是部署余量建议，不是最小容量测量。

1. 解压到可写目录。不要把运行目录放进会自动公开同步的源码仓库。
2. 安装基础运行环境（已有则无需重复安装）：

```bash
brew install openjdk@21 mysql@8.4 python
```

3. 双击 `启动链证.command`；或在项目目录运行：

```bash
/opt/homebrew/bin/python3 scripts/launch.py
```

4. 首次启动会下载固定版本的FISCO、Fabric、Syft和Grype并校验摘要，创建私有数据库和两套网络。交付包附Go预构建程序，运行不需要Go、Maven和Node.js。
5. 浏览器首次进入时创建管理员。请保存自己设置的密码；项目没有通用默认密码。
6. 在“组织成员”创建同组织REVIEWER账号。该账号用于独立审核，发布者不能审核自己的分析。
7. 漏洞库首次下载与导入体积较大，需要网络和时间。界面显示“可用”后再开始扫描。

服务地址与端口：应用4192，MySQL13316，节点RPC21200—21204，P2P31300—31304，均绑定本机。系统不会占用默认MySQL3306，也不会重置其他数据库。

关闭启动终端或双击 `停止链证.command` 可停止本项目服务。运行中再次启动只打开已有应用。`scripts/restart-backend.py` 为兼容测试保留旧文件名，现在会重启本项目数据库、节点和应用整个受管服务组。

## 从源码构建

另需Node.js22以上、npm、Maven3.9、Go1.26.4以上。Go可通过PATH或TRUSTLEDGER_GO指定；脚本会优先找到PATH中的Maven，也兼容本机IntelliJ捆绑的Maven。

```bash
brew install node maven go
./scripts/build.sh
```

构建依次执行锁文件安装、Solidity0.8.11合约编译、Vue类型检查和构建、清理旧Java构建目录、执行默认测试与打包，更新 `release/SHA256SUMS`。运行进程使用按摘要命名的JAR副本，构建不会改写正在加载的文件。改完源码后重启应用使新构建生效。

## 命令行使用

从项目根目录运行。密码隐藏输入，不写进命令行历史。

```bash
python3 cli/trustledger.py login --username YOUR_USERNAME
python3 cli/trustledger.py identity create --name '课程样例' --slug course-demo --ecosystem Node.js
python3 cli/trustledger.py identity list
```

把返回的身份ID、分析ID和发布ID填入相应参数。创建返回PENDING时须等待链确认。

```bash
python3 cli/trustledger.py sbom generate --file tests/fixtures/node-sample.zip --out runtime/my-sbom
python3 cli/trustledger.py scan analyze --software SOFTWARE_ID --version 1.0.0 --file tests/fixtures/node-sample.zip --wait
python3 cli/trustledger.py scan report --id ANALYSIS_ID
```

审核须先退出发布账号，再用同组织审核账号登录。审核确认后由原软件所有者重新登录发布。

```bash
python3 cli/trustledger.py scan review --id ANALYSIS_ID --decision approve --note '已核对组件与分析材料'
python3 cli/trustledger.py release publish --run ANALYSIS_ID
python3 cli/trustledger.py release list
python3 cli/trustledger.py verify --id PUBLICATION_ID --file tests/fixtures/node-sample.zip
python3 cli/trustledger.py export --id PUBLICATION_ID --out evidence.zip
python3 cli/trustledger.py logout
```

`sbom generate`独立运行，无需登录或启动Web服务，但需要本机扫描工具和release JAR。其余工具调用本机API。更多参数使用 `--help`；轮换或停用需要传入当前revision。CLI Cookie仅保存在本机runtime，退出会删除对应Cookie文件。

## 复现测试

### 默认与真实链测试

```bash
python3 scripts/run-java-tests.py unit
python3 scripts/test_export_catalog.py
```

真实链测试要求应用的五节点已经启动；测试另行部署测试合约，不覆盖应用合约。

```bash
python3 scripts/run-java-tests.py chain
```

### MySQL事务与并发测试

先停止应用，再在终端A仅运行基础服务，避免实际后台工作者领取测试任务：

```bash
python3 scripts/stop.py
python3 scripts/dev-services.py
```

在终端B同一项目目录运行：

```bash
python3 scripts/run-java-tests.py database
```

完成后在终端A按Control+C，重新双击启动脚本。数据库测试仅清理自己创建的临时任务，不删除现有业务记录。

### HTTP、CLI与故障验收

先在页面创建同组织ADMIN与REVIEWER两个专用验收账号，再记录到仅本机可读的文件：

```bash
python3 tests/configure_accounts.py
python3 tests/acceptance_flow.py
python3 tests/integration_flow.py
python3 tests/cli_flow.py
```

验收脚本会创建自己的组织、账号、资产和版本；集成测试会撤销或停用它刚创建的记录，因此不要把验收生成记录当作长期有效发布。未提供验收密码的全新源码包不能直接执行这些已登录场景。

以下故障测试会中断、暂停或重启本项目服务，执行前保存页面表单。不会关闭其他应用或其他项目的链。

```bash
python3 tests/recovery_flow.py
python3 tests/node_fault_flow.py
```

性能测试和120份Schema校验需漏洞库已就绪：

```bash
python3 tests/benchmark_tools.py
python3 scripts/run-java-tests.py schema
python3 tests/identity_and_read_benchmark.py
```

本次V2.2证据：默认Java91项、DIF驱动14项、真实DID互操作10组、W3C原始套件5组336项均通过；真实双链HTTP生命周期10项、部分提交恢复及四项目性能重新执行。Fabric链码9项与原V2.0集成、目录、Schema和备份测试保留为历史证据，不冒充本次全部重跑；各类数量不合并夸大。

交付前已更新Vue3.5.46、Vite7.3.8与ECharts6.1.0；Solidity编译器保留0.8.11，仅将tmp固定到0.2.7。两组npm audit在本次检查中均为0项已知问题，合约产物摘要不变。原始结果与检查边界见 `docs/evidence/dependency-audit.json`。

## 完整性、备份与范围

- `release/SHA256SUMS`标识应用JAR，`tools/manifest.json`标识本机官方工具；交付包另有文件清单。
- runtime中的数据库、节点、主密钥和原文共同构成可恢复状态。不要只备份数据库或只拷贝主密钥。
- 停止后用 `python3 scripts/backup.py create /绝对路径/全新私有备份目录` 创建冷备份；`verify`校验；`restore`只接受不存在的新目标目录。完整步骤见维护指南。
- 两套链均位于同一台Mac；Fabric客户证书由本机签发并托管，FISCO密钥由本机加密托管。未完成外部安全审计、多主机灾难演练或生产部署。
- 软件核验通过表示文件、签名、证据及当前链状态一致，不表示没有漏洞。未提供文件为RECORD_VERIFIED；链不可用为UNKNOWN。
- 尚未覆盖旧方案中的六角色、任意草稿编辑、主动取消任务、100MB上传、1000资产/5000版本容量、自动每日备份、跨来源漏洞语义合并和独立通用链验证器。

项目借鉴与直接依赖见NOTICE；上游选定示例共87个顶层用例通过，不表示已经运行四个完整开源平台。课程作者应理解和复核AI辅助完成的代码与文档，并按课程要求披露协助情况。

## 本次双链与DID修正

Fabric是身份权威账本，保存创建、文档修订、密钥轮换、停用和历史。原Solidity存证与发布合约继续读取FISCO身份镜像。应用先提交Fabric，再确认FISCO；出现中断则保留PENDING或UNKNOWN并补交。这是受信任应用协调的最终一致性，不是无需信任的跨链证明或跨链原子交易。

原DID和发布记录不改号：迁移逐项比对FISCO当前状态、全部历史文档摘要和密钥。新DID使用Fabric网络指纹与identity命名空间。解析结果的versionId是ASCII字符串；失败返回error、null文档和空文档元数据；resolve成功不带contentType。方法约定见docs/did-profile.json，响应类型见OpenAPI。这是本机受组织权限约束的自定义DID方法，没有宣称经过W3C官方认证。

Fabric排序端口27050至27054，记账节点27151和27161，链码27999；另有本机管理和健康端口。全部仅绑定127.0.0.1。完整冷备份现在包括runtime/fabric中的账本、MSP、客户端证书和密钥。

新增复现入口：

```bash
go test -C fabric ./...
python3 tests/dual_chain_flow.py
python3 tests/prepare_real_projects.py
python3 tests/real_project_benchmark.py
python3 tests/dual_chain_fault.py
```

故障脚本会短暂暂停本项目两个FISCO节点，并在finally中恢复。不要与性能脚本同时运行。性能输入包括Maven和Ant的官方二进制发行包，以及Juice Shop和NodeBB完整源码补入固定依赖锁文件的测试包，没有运行被分析应用。源码包不附大体积ZIP；准备脚本按清单下载原件、校验摘要并添加随包保存的锁文件，不重新解析依赖。每个项目3次SBOM与完整分析，包含首轮但不清空操作系统缓存；漏洞库准备不计入操作耗时。结果适用于记录的输入规模和本机条件。

启动对首次Fabric绑定进行有限重试。FISCO网络不再使用原生SDK线程或WebSocket连接；FiscoRpc采用JDK HTTPS，验证CA、客户端证书和节点叶证书，使用独立TLS上下文避免节点会话复用错误。读取允许节点切换；结果不明的交易不在传输层直接重发，由原操作编号核查恢复。


## V2.2 DID互操作与通信验证

新身份与新修订使用JsonWebKey2020和secp256k1 JWK；旧存证不重写，解析时验证原摘要后规范化公钥。新增HTTP解析绑定、历史versionId、JSON表示及5分钟用途受限的身份控制证明。第三方驱动、使用方法、访问权限及挑战防重放责任见 `integrations/did-resolver/README.md`。这里验证本项目方法与通用库的接口及签名互操作，没有宣称公共解析服务注册或W3C认证。

```bash
JAVA_HOME=/opt/homebrew/opt/openjdk@21 mvn test
npm --prefix integrations/did-resolver ci --ignore-scripts
npm --prefix integrations/did-resolver test
npm --prefix integrations/did-resolver run test:live
python3 tests/run_did_w3c.py
python3 tests/fisco_transport_soak.py --seconds 600
```

实时测试需要已经启动的本机系统及专用验收账户；旧身份兼容测试还需要留存的旧链基线。W3C测试从真实接口输出生成夹具，固定上游提交且不改断言。连续访问测试不得与暂停节点或重启服务的故障测试同时执行。原生SDK基线探针仅供故障诊断，不属于正常应用启动或默认测试。

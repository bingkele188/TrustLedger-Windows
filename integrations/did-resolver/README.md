# TrustLedger DID 互操作适配器

这是本项目编写的 `did:trustledger` 方法驱动，接入 DIF 的 `did-resolver` 6.0.0。验证签名使用外部 `did-jwt` 9.0.3；JSON-LD 展开使用 `jsonld` 9.0.0。它不是 DIF Universal Resolver 公共服务注册，也不代表 W3C 认证。

## 使用与边界

```js
import { Resolver } from 'did-resolver';
import { verifyJWT } from 'did-jwt';
import { getResolver, verifyControlProof } from './index.mjs';

// authenticatedFetch 由调用方提供，携带本项目已登录会话。
const resolver = new Resolver(getResolver({ fetch: authenticatedFetch }), { cache: false });
const result = await resolver.resolve(did);
const historical = await resolver.resolve(did + '?versionId=1');
const checked = await verifyControlProof(jwt, {
  resolver, verifyJWT, audience: 'urn:example:verifier', nonce: challenge
});
```

`verifyControlProof` 强制重新解析，检查签名、受众、挑战码、用途与停用状态，避免换钥后继续使用缓存公钥。验证方还必须自行保存并一次性消费不可预测的挑战码。此工具不是完整的单点登录或凭证钱包。需要组织授权；浏览器匿名查询与跨组织联合身份认证没有开放。

新文档使用 `JsonWebKey2020` 和 secp256k1 JWK。旧文档先核对两条链上的摘要及原始文件，再将旧公钥转换为等价 JWK 返回；不修改旧文件或账本。`sourceDocumentHash` 始终对应原始文件，而不是规范化后的 JSON 字符串。

HTTP 入口 `/1.0/identifiers/{did}` 支持 `application/json` 解析信封和 `application/did+json` 文档。停用身份的原始文档请求返回 410 与元数据；解析信封保留历史文档并设置 `deactivated=true`。`versionId` 支持确定的历史修订；不支持 `versionTime`、服务解引用或 JSON-LD HTTP 表示。

## 复现

先启动本项目，在根目录运行 `python3 tests/configure_accounts.py` 配置专用验收账户。此本机私有文件不会进入交付包。

```bash
npm ci --ignore-scripts
npm test
npm run test:live
```

实时检查创建独立的软件身份，并在最后停用该验收身份。它调用真实 HTTP、Fabric 和 FISCO；不改业务记录。输出 `docs/evidence/did-interop-live.json` 与真实响应夹具 `did-w3c-fixtures.json`，不输出会话或私钥。旧版本兼容检查使用当前项目留存的旧身份；全新链无该记录时，应先按旧版本建立基线，不能把缺少旧链数据当作兼容通过。

在项目根目录运行 `python3 tests/run_did_w3c.py`，自动取得固定提交的 W3C 测试套件，检查刚捕获的响应。上游断言不修改；覆盖 DID 标识、核心属性、JSON 生产与消费、解析与元数据。未实现的可选功能不计为通过。上游旧套件对表示错误的 `contentType` 断言不区分成功/失败，此类错误由项目 Java 与真实 HTTP 测试覆盖，未改动上游断言来取得通过。

JSON-LD 上下文保存在 `contexts/`，来源和 SHA-256 见 `manifest.json`；安全展开时仅加载这两个固定资源，不远程获取任意上下文。

## 来源

- https://github.com/decentralized-identity/did-resolver
- https://github.com/decentralized-identity/did-jwt
- https://github.com/digitalbazaar/jsonld.js
- https://github.com/w3c/did-test-suite/tree/939b31d07d5b1699340ac0702ec0fa46ffcdef0a
- https://www.w3.org/TR/did/

驱动和实时场景由本项目编写；解析框架、密码验证、JSON-LD 算法及标准断言由上述开源项目提供。

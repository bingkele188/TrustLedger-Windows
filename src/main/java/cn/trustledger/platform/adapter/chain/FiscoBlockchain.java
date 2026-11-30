package cn.trustledger.platform.adapter.chain;

import cn.trustledger.platform.adapter.crypto.LocalKeyVault;
import cn.trustledger.platform.adapter.persistence.PlatformMapper;
import cn.trustledger.platform.application.*;
import cn.trustledger.platform.domain.*;
import cn.trustledger.platform.port.Blockchain;
import java.math.BigInteger;
import java.net.*;
import java.nio.file.*;
import java.util.*;
import org.fisco.bcos.sdk.jni.utilities.tx.TransactionBuilderJniObj;
import org.fisco.bcos.sdk.v3.codec.ContractCodec;
import org.fisco.bcos.sdk.v3.crypto.CryptoSuite;
import org.fisco.bcos.sdk.v3.model.TransactionReceipt;
import org.fisco.bcos.sdk.v3.utils.Hex;
import org.springframework.stereotype.Component;

@Component
public class FiscoBlockchain implements Blockchain {
  private static final List<String> NAMES =
      List.of(
          "OrganizationRegistry",
          "SoftwareIdentityRegistry",
          "ScanEvidenceRegistry",
          "SoftwareReleaseRegistry");
  private final LocalKeyVault keys;
  private final FiscoRpc rpc;
  private final ContractCodec codec = new ContractCodec(new CryptoSuite(0), false);
  private final String administrator;
  private final Map<String, Object> deployment = new LinkedHashMap<>();
  private final Map<String, String> abis = new HashMap<>();
  private final Path file;
  private final String operationTopic;

  public FiscoBlockchain(PathsConfig paths, LocalKeyVault keys, PlatformMapper settings)
      throws Exception {
    this.keys = keys;
    String root = settings.setting("chain-root-key");
    if (root == null) {
      root = keys.create().id();
      settings.settingPut("chain-root-key", root);
    }
    administrator = root;
    file = paths.runtime.resolve("deployment.json");
    rpc = new FiscoRpc(paths.runtime);
    for (String n : NAMES) abis.put(n, resource(n + ".abi"));
    String genesis = genesis();
    if (Files.exists(file)) deployment.putAll(Json.map(Files.readString(file)));
    if (deployment.containsKey("genesis") && !genesis.equals(deployment.get("genesis")))
      throw new IllegalStateException("网络指纹改变，请恢复原链");
    deployment.put("genesis", genesis);
    deployment.put("group", "group0");
    deployment.put("chain", "chain0");
    deploy(NAMES.get(0), List.of());
    deploy(NAMES.get(1), List.of(address(NAMES.get(0)), Digests.bytes(genesis)));
    deploy(NAMES.get(2), List.of(address(NAMES.get(0)), address(NAMES.get(1))));
    deploy(
        NAMES.get(3),
        List.of(address(NAMES.get(1)), address(NAMES.get(2)), Digests.bytes(genesis)));
    operationTopic =
        new CryptoSuite(0)
            .hash("OperationApplied(bytes32,bytes32,address)")
            .replaceFirst("^0x", "");
  }

  private static String resource(String n) throws Exception {
    try (var in = FiscoBlockchain.class.getResourceAsStream("/contracts/" + n)) {
      if (in == null) throw new IllegalStateException("合约编译产物缺失");
      return new String(in.readAllBytes(), java.nio.charset.StandardCharsets.UTF_8);
    }
  }

  private String genesis() {
    String hash = rpc.read("getBlockHashByNumber", List.of("group0", "", 0)).asText();
    if (!hash.matches("0x[0-9a-fA-F]{64}")) throw new IllegalStateException("创世区块不可用");
    return hash;
  }

  private TransactionReceipt transaction(String key, String to, byte[] input, String abi)
      throws Exception {
    long block = rpc.read("getBlockNumber", List.of("group0", "")).longValue();
    // The SDK is used for offline encoding/signing only: no native RPC/TLS handle is created.
    var signed = TransactionBuilderJniObj.createSignedTransaction(keys.load(key).getJniKeyPair(),
        "group0", "chain0", to, Hex.toHexString(input), abi, block + 500, 0, "");
    TransactionReceipt receipt = Json.M.treeToValue(rpc.submit(signed.getSignedTx()), TransactionReceipt.class);
    if (receipt == null || receipt.getTransactionHash() == null
        || !signed.getTxHash().replaceFirst("^0x", "")
            .equalsIgnoreCase(receipt.getTransactionHash().replaceFirst("^0x", "")))
      throw new IllegalStateException("交易回执摘要不匹配");
    return receipt;
  }

  private void deploy(String n, List<Object> args) throws Exception {
    if (deployment.containsKey(n)) return;
    var r = transaction(administrator, "",
        codec.encodeConstructor(abis.get(n), resource(n + ".bin"), args), abis.get(n));
    if (r == null || !r.isStatusOK()) throw new IllegalStateException("部署失败: " + n);
    deployment.put(n, r.getContractAddress());
    Path temp = file.resolveSibling("deployment.json.tmp");
    Files.writeString(temp, Json.write(deployment));
    Files.move(temp, file, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING);
  }

  private void assertNetwork() {
    String current = genesis();
    if (!Objects.equals(deployment.get("genesis"), current))
      throw new IllegalStateException("链不可用或创世指纹不符");
  }

  public static List<Object> decode(List<String> args) {
    List<Object> out = new ArrayList<>();
    for (String a : args) {
      String v = a.substring(2);
      out.add(
          switch (a.substring(0, 2)) {
            case "h:", "b:" -> Digests.bytes(v);
            case "i:" -> new BigInteger(v);
            case "z:" -> Boolean.parseBoolean(v);
            case "a:", "s:" -> v;
            default -> throw new IllegalArgumentException("合约参数类型无效");
          });
    }
    return out;
  }

  public synchronized List<Object> call(String contract, String method, List<String> args) {
    try {
      assertNetwork();
      byte[] input = codec.encodeMethod(abis.get(contract), method, decode(args));
      var result = rpc.read("call", List.of("group0", "", address(contract), Hex.toHexStringWithPrefix(input)));
      if (!result.path("status").isIntegralNumber() || result.path("status").intValue() != 0)
        throw new IllegalStateException("合约查询失败");
      return codec.decodeMethodOutputAndGetObject(abis.get(contract), method, result.path("output").asText()).getLeft();
    } catch (Exception e) {
      throw new IllegalStateException("链上读取未完成", e);
    }
  }

  public synchronized Receipt send(String contract, String method, String key, List<String> args) {
    try {
      assertNetwork();
      TransactionReceipt r = transaction(key, address(contract),
          codec.encodeMethod(abis.get(contract), method, decode(args)), "");
      if (r == null) throw new IllegalStateException("回执缺失");
      if (!r.isStatusOK()) throw new Rejected("合约拒绝操作: " + r.getStatus());
      return new Receipt(r.getTransactionHash(), r.getBlockNumber().longValue());
    } catch (Rejected e) {
      throw e;
    } catch (Exception e) {
      throw new IllegalStateException("交易回执尚未确认", e);
    }
  }

  public synchronized Receipt applied(
      String contract, String op, String expectedActor, String method, List<String> args) {
    List<Object> values = call(contract, "operations", List.of("h:" + op));
    String actor = values.get(1).toString();
    if (actor.equalsIgnoreCase("0x0000000000000000000000000000000000000000")) return null;
    String expected =
        expectedActor.isEmpty() ? keys.describe(administrator).address() : expectedActor;
    OperationPayload.requireMatch(
        OperationPayload.hash(abis.get(contract), method, op, args),
        values.get(0),
        expected,
        actor);
    long block = new BigInteger(values.get(2).toString()).longValue();
    for (var e : events(block))
      if (op.equals(e.operationHash()) && e.contract().equalsIgnoreCase(address(contract)))
        return new Receipt(e.tx(), block);
    throw new IllegalStateException("已执行操作的事件尚未取得");
  }

  public String network() {
    return deployment.get("genesis").toString().replaceFirst("^0x", "");
  }

  public String address(String n) {
    return Objects.toString(deployment.get(n), "");
  }

  public String rootKey() {
    return administrator;
  }

  public synchronized long height() {
    assertNetwork();
    return rpc.read("getBlockNumber", List.of("group0", "")).longValue();
  }

  public synchronized List<Event> events(long number) {
    assertNetwork();
    var block = rpc.read("getBlockByNumber", List.of("group0", "", number, false, true));
    if (!block.path("transactions").isArray()) throw new IllegalStateException("区块内容缺失");
    List<Event> result = new ArrayList<>();
    for (var hash : block.path("transactions")) {
      String txHash = hash.isTextual() ? hash.asText() : hash.path("hash").asText();
      TransactionReceipt r;
      try { r = Json.M.treeToValue(rpc.read("getTransactionReceipt", List.of("group0", "", txHash, false)), TransactionReceipt.class); }
      catch (Exception e) { throw new IllegalStateException("回执读取未完成", e); }
      if (r == null) throw new IllegalStateException("回执暂不可读，保持游标");
      if (!r.isStatusOK()) continue;
      var logs = r.getLogEntries();
      if (logs == null) continue;
      for (int i = 0; i < logs.size(); i++) {
        var log = logs.get(i);
        if (NAMES.stream()
            .noneMatch(
                n ->
                    address(n)
                        .replaceFirst("^0x", "")
                        .equalsIgnoreCase(log.getAddress().replaceFirst("^0x", "")))) continue;
        List<String> topics = log.getTopics();
        String op =
            topics.size() > 1
                    && topics.get(0).replaceFirst("^0x", "").equalsIgnoreCase(operationTopic)
                ? topics.get(1).replaceFirst("^0x", "")
                : null;
        result.add(
            new Event(
                txHash,
                i,
                "0x" + log.getAddress().replaceFirst("^0x", ""),
                number,
                topics,
                log.getData(),
                op));
      }
    }
    return result;
  }

  public synchronized Map<String, Object> status() {
    Map<String, Object> m = new LinkedHashMap<>(deployment);
    m.put("engine", "FISCO BCOS 3.16.4");
    m.put("transport", "JDK HTTPS mTLS + pinned node certificates");
    try {
      m.put("height", height());
      m.put("sealers", rpc.read("getSealerList", List.of("group0", "")).size());
      m.put("connected", true);
    } catch (Exception e) {
      m.put("connected", false);
      m.put("message", "链上状态暂不可核查");
    }
    List<Object> nodes = new ArrayList<>();
    for (int i = 0; i < 5; i++) {
      boolean ready;
      try (Socket s = new Socket()) {
        s.connect(new InetSocketAddress("127.0.0.1", 21200 + i), 200);
        ready = true;
      } catch (Exception e) {
        ready = false;
      }
      nodes.add(Map.of("name", "node" + i, "port", 21200 + i, "reachable", ready));
    }
    m.put("nodes", nodes);
    m.put("topology", "五个本机共识节点；仅用于单机课程实验");
    return m;
  }

}

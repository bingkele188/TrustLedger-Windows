package cn.trustledger.platform.adapter.chain;

import cn.trustledger.platform.domain.Digests;
import cn.trustledger.platform.port.Blockchain;
import java.util.*;
import org.fisco.bcos.sdk.v3.codec.ContractCodec;
import org.fisco.bcos.sdk.v3.crypto.CryptoSuite;

/** Reproduce OperationLedger.once exactly, including dynamic ABI argument offsets. */
public final class OperationPayload {
  private OperationPayload() {}

  public static String hash(String abi, String method, String op, List<String> args) {
    try {
      var crypto = new CryptoSuite(0);
      List<Object> values = new ArrayList<>();
      values.add(Digests.bytes(op));
      values.addAll(FiscoBlockchain.decode(args));
      byte[] call = new ContractCodec(crypto, false).encodeMethod(abi, method, values);
      byte[] payload = new byte[call.length - 32];
      System.arraycopy(call, 0, payload, 0, 4);
      System.arraycopy(call, 36, payload, 4, call.length - 36);
      return HexFormat.of().formatHex(crypto.hash(payload));
    } catch (Exception e) {
      throw new IllegalArgumentException("无法重建链命令载荷", e);
    }
  }

  public static void requireMatch(
      String expectedHash, Object storedHash, String expectedActor, String storedActor) {
    String actual =
        storedHash instanceof byte[] b
            ? HexFormat.of().formatHex(b)
            : storedHash.toString().replaceFirst("^0x", "");
    if (!expectedHash.equalsIgnoreCase(actual))
      throw new Blockchain.Rejected("操作编号对应的链上载荷与本地意图不一致");
    if (!expectedActor.equalsIgnoreCase(storedActor)) throw new Blockchain.Rejected("操作编号签名者不一致");
  }
}

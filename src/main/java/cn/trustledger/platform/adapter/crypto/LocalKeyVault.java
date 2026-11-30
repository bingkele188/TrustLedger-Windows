package cn.trustledger.platform.adapter.crypto;

import cn.trustledger.platform.adapter.persistence.KeyMapper;
import cn.trustledger.platform.application.PathsConfig;
import cn.trustledger.platform.domain.*;
import cn.trustledger.platform.port.KeyVault;
import java.nio.file.*;
import java.util.*;
import org.fisco.bcos.sdk.v3.crypto.*;
import org.fisco.bcos.sdk.v3.crypto.keypair.*;
import org.fisco.bcos.sdk.v3.crypto.signature.*;
import org.springframework.stereotype.Component;

@Component
public class LocalKeyVault implements KeyVault {
  private final KeyMapper rows;
  private final Encryption encryption;
  private final CryptoSuite crypto = new CryptoSuite(0);

  public LocalKeyVault(KeyMapper rows, PathsConfig paths) throws Exception {
    this.rows = rows;
    if (!Files.exists(paths.runtime.resolve("master.key")) && rows.count() > 0)
      throw new IllegalStateException("缺少原主密钥，禁止生成替代密钥");
    encryption = new Encryption(paths.runtime);
  }

  public Key create() {
    try {
      CryptoKeyPair key = crypto.generateRandomKeyPair();
      String id = UUID.randomUUID().toString();
      rows.insert(
          id, key.getAddress(), key.getHexPublicKey(), encryption.encrypt(key.getHexPrivateKey()));
      return new Key(id, key.getAddress(), key.getHexPublicKey());
    } catch (Exception e) {
      throw new IllegalStateException("密钥保存失败", e);
    }
  }

  public Key describe(String id) {
    Map<String, Object> r = rows.get(id);
    Problem.require(r != null, 404, "签名密钥不存在");
    return new Key(id, r.get("address").toString(), r.get("public_hex").toString());
  }

  public CryptoKeyPair load(String id) {
    try {
      Map<String, Object> r = rows.get(id);
      if (r == null) throw new IllegalStateException("密钥不存在");
      return crypto.loadKeyPair(encryption.decrypt(r.get("ciphertext").toString()));
    } catch (Exception e) {
      throw new IllegalStateException("无法解密签名密钥，请恢复原主密钥", e);
    }
  }

  public String sign(String id, String digest) {
    ECDSASignatureResult sig = (ECDSASignatureResult) crypto.sign(Digests.bytes(digest), load(id));
    int v = Byte.toUnsignedInt(sig.getV());
    if (v < 27) v += 27;
    return HexFormat.of().formatHex(sig.getR())
        + HexFormat.of().formatHex(sig.getS())
        + String.format("%02x", v);
  }

  public boolean verify(String pub, String digest, String signature) {
    try {
      byte[] sig = Digests.bytes(signature);
      if (sig.length != 65) return false;
      int v = Byte.toUnsignedInt(sig[64]);
      if (v == 27 || v == 28) sig[64] = (byte) (v - 27);
      else if (v != 0 && v != 1) return false;
      return crypto.verify(pub, Digests.bytes(digest), sig);
    } catch (Exception e) {
      return false;
    }
  }
}

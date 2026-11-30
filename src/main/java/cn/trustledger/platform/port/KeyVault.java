package cn.trustledger.platform.port;

public interface KeyVault {
  record Key(String id, String address, String publicHex) {}

  Key create();

  Key describe(String id);

  String sign(String id, String digest);

  boolean verify(String publicHex, String digest, String signature);
}

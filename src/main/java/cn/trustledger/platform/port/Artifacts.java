package cn.trustledger.platform.port;

public interface Artifacts {
  String put(byte[] data, String mediaType);

  byte[] read(String hash);

  boolean valid(String hash);
}

package cn.trustledger.platform.port;

public interface Jobs {
  String enqueue(String kind, String entity);
}

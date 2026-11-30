package cn.trustledger.platform.port;

public interface AuditLog {
  void add(String actor, String action, String entity, String result, String detail);
}

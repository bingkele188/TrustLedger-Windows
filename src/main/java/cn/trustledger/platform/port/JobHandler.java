package cn.trustledger.platform.port;

import java.util.Map;

public interface JobHandler {
  String kind();

  Map<String, Object> execute(String entity, Runnable checkLease) throws Exception;

  void complete(String entity, Map<String, Object> result);

  default void failed(String entity, String reason) {}

  class PermanentFailure extends RuntimeException {
    public PermanentFailure(String m) {
      super(m);
    }
  }
}

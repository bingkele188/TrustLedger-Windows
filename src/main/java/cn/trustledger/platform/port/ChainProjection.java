package cn.trustledger.platform.port;

import java.util.Map;

public interface ChainProjection {
  boolean supports(String kind);

  void confirmed(String kind, String entity, Map<String, Object> projection);

  default void failed(String kind, String entity, String reason) {}
}

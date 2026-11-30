package cn.trustledger.platform.port;

import java.util.*;

public interface ChainCommands {
  String enqueue(
      String id,
      String kind,
      String entity,
      String actor,
      String contract,
      String method,
      List<String> args,
      Map<String, Object> projection);

  default String enqueue(
      String kind,
      String entity,
      String actor,
      String contract,
      String method,
      List<String> args,
      Map<String, Object> projection) {
    return enqueue(
        UUID.randomUUID().toString(), kind, entity, actor, contract, method, args, projection);
  }
}

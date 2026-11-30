package cn.trustledger.platform.port;

import java.util.*;

public interface Blockchain {
  record Receipt(String tx, long block) {}

  record Event(
      String tx,
      int ordinal,
      String contract,
      long block,
      List<String> topics,
      String data,
      String operationHash) {}

  List<Object> call(String contract, String method, List<String> args);

  Receipt send(String contract, String method, String keyId, List<String> args);

  Receipt applied(
      String contract,
      String operationHash,
      String expectedActor,
      String method,
      List<String> args);

  Map<String, Object> status();

  String network();

  default String identityNetwork() { return network(); }

  default Map<String,Object> identityEvidence(String id) { return Map.of(); }

  String address(String contract);

  String rootKey();

  long height();

  List<Event> events(long block);

  class Rejected extends RuntimeException {
    public Rejected(String m) {
      super(m);
    }
  }
}

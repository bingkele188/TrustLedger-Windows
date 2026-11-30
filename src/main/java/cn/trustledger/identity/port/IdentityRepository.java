package cn.trustledger.identity.port;

import java.util.*;

public interface IdentityRepository {
  Map<String, Object> get(String id);

  Map<String, Object> lock(String id);

  Map<String, Object> byDid(String did);

  List<Map<String, Object>> list(long org);

  List<Map<String, Object>> history(String id);

  void insert(Map<String, Object> row);

  void pending(String id, String op);

  void revision(Map<String, Object> row);

  void apply(Map<String, Object> row);

  void failed(String id);

  void revisionState(String id, long revision, String state);
}

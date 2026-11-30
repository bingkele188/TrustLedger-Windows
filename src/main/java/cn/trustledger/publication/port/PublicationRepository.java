package cn.trustledger.publication.port;

import java.util.*;

public interface PublicationRepository {
  Map<String, Object> get(String id);

  Map<String, Object> byVersion(String id);

  List<Map<String, Object>> list(long org);

  void insert(Map<String, Object> row);
  int retryFailed(Map<String, Object> row);

  void state(String id, String state);

  void pending(String id, String op, String reason);

  long pendingForOwner(String owner);
}

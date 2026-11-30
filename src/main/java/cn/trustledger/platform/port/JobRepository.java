package cn.trustledger.platform.port;

import java.util.*;

public interface JobRepository {
  void enqueue(String id, String kind, String entity);

  Map<String, Object> claim();

  void lease(String id, String worker);

  Map<String, Object> lock(String id);

  int heartbeat(String id, String worker, long fence);

  int owns(String id, String worker, long fence);

  int finish(String id, long fence, String state, String error, int delay);

  List<Map<String, Object>> list();

  int pending(String kind);

  int retry(String id);
}

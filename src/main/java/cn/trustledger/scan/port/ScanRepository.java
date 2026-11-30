package cn.trustledger.scan.port;

import java.util.*;

public interface ScanRepository {
  void insert(Map<String, Object> r);

  Map<String, Object> get(String id);

  Map<String, Object> lock(String id);

  List<Map<String, Object>> list(long org, String version);

  void outputs(Map<String, Object> r);

  void pending(String id, String operation, String state);

  void state(String id, String state);

  void reviewed(String id, String reviewer, String note);

  void failed(String id, String error);

  void component(String id, Map<String, Object> r);

  void dependency(String id, Map<String, Object> r);

  void finding(String id, Map<String, Object> r);

  List<Map<String, Object>> components(String id);

  List<Map<String, Object>> dependencies(String id);

  List<Map<String, Object>> findings(String id);
}

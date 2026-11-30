package cn.trustledger.software.port;

import java.util.*;

public interface SoftwareRepository {
  void insert(Map<String, Object> row);

  List<Map<String, Object>> list(long org, String q, int offset, int limit);

  Map<String, Object> get(String id);

  List<Map<String, Object>> versions(String id);

  Map<String, Object> version(String id);

  void insertVersion(Map<String, Object> row);

  long count(long org);
}

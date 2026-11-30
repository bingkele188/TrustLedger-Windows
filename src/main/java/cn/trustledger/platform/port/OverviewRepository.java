package cn.trustledger.platform.port;

import java.util.*;

public interface OverviewRepository {
  Map<String, Object> counts(long org);

  List<Map<String, Object>> severity(long org);

  List<Map<String, Object>> activity(long org);

  List<Map<String, Object>> ecosystems(long org);
}

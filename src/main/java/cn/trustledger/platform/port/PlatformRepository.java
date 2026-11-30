package cn.trustledger.platform.port;

import java.util.*;

public interface PlatformRepository {
  String lockSystem(String name);

  String setting(String name);

  void settingPut(String name, String value);

  Map<String, Object> commandLock(String id);

  Map<String, Object> claimCommand();

  void leaseCommand(String id, String worker);

  void enqueue(Map<String, Object> input);

  int finish(String id, long fence, String state, String tx, Long block, String error, int delay);

  Map<String, Object> commandByOperation(String op);

  Long cursor(String network);

  void cursorInit(String network);

  int advance(String network, long expected, long next);

  void event(Map<String, Object> input);

  void reconciled(String id, String tx, long block);

  List<Map<String, Object>> commands();

  List<Map<String, Object>> audits();

  List<Map<String, Object>> cursors();

  List<Map<String, Object>> events();

  int retry(String id);

  void rewindCursor(String network);
}

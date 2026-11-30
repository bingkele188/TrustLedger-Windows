package cn.trustledger.iam.port;

import cn.trustledger.iam.domain.Actor;
import java.util.*;

public interface IamRepository {
  long count();

  String lockPublisher(String id);

  String lockSetup();

  Map<String, Object> credentials(String username);

  Actor actor(String id);

  List<Map<String, Object>> users(long org);

  List<Map<String, Object>> organizations();

  void organization(Map<String, Object> input);

  void insert(Map<String, Object> input);

  void chainConfirmed(String id);

  void organizationDid(long org, String id);

  Map<String, Object> organizationById(long org);
}

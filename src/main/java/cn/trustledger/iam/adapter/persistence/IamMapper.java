package cn.trustledger.iam.adapter.persistence;

import cn.trustledger.iam.domain.Actor;
import cn.trustledger.iam.port.IamRepository;
import java.util.*;
import org.apache.ibatis.annotations.*;

@Mapper
public interface IamMapper extends IamRepository {
  @Select("SELECT id FROM actors WHERE id=#{id} FOR UPDATE")
  String lockPublisher(String id);

  @Select("SELECT name FROM system_locks WHERE name='INITIAL_SETUP' FOR UPDATE")
  String lockSetup();

  @Select("SELECT COUNT(*) FROM actors")
  long count();

  @Select("SELECT * FROM actors WHERE username=#{username}")
  Map<String, Object> credentials(String username);

  @Select(
      "SELECT a.id,a.username,a.role,a.org,a.key_id,a.enabled,a.chain_status,k.address FROM actors"
          + " a JOIN signing_keys k ON k.id=a.key_id WHERE a.id=#{id}")
  Actor actor(String id);

  @Select(
      "SELECT a.id,a.username,a.role,a.org,a.enabled,a.chain_status,a.created,k.address FROM actors"
          + " a JOIN signing_keys k ON k.id=a.key_id WHERE a.org=#{org} ORDER BY a.created")
  List<Map<String, Object>> users(long org);

  @Select("SELECT * FROM organizations ORDER BY id")
  List<Map<String, Object>> organizations();

  @Insert("INSERT INTO organizations(name) VALUES(#{name})")
  @Options(useGeneratedKeys = true, keyProperty = "id")
  void organization(Map<String, Object> input);

  @Insert(
      "INSERT INTO actors(id,username,password_hash,role,org,key_id)"
          + " VALUES(#{id},#{username},#{passwordHash},#{role},#{org},#{keyId})")
  void insert(Map<String, Object> input);

  @Update("UPDATE actors SET chain_status='CONFIRMED' WHERE id=#{id}")
  void chainConfirmed(String id);

  @Update("UPDATE organizations SET did_id=#{id} WHERE id=#{org}")
  void organizationDid(@Param("org") long org, @Param("id") String id);

  @Select("SELECT * FROM organizations WHERE id=#{org} FOR UPDATE")
  Map<String, Object> organizationById(long org);
}

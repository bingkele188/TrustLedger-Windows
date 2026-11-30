package cn.trustledger.identity.adapter.persistence;

import cn.trustledger.identity.port.IdentityRepository;
import java.util.*;
import org.apache.ibatis.annotations.*;

@Mapper
public interface IdentityMapper extends IdentityRepository {
  @Select("SELECT * FROM identities WHERE document_hash IS NOT NULL ORDER BY created,id")
  List<Map<String, Object>> confirmedIdentities();

  @Select("SELECT * FROM identities WHERE id=#{id}")
  Map<String, Object> get(String id);

  @Select("SELECT * FROM identities WHERE id=#{id} FOR UPDATE")
  Map<String, Object> lock(String id);

  @Select("SELECT * FROM identities WHERE did=#{did}")
  Map<String, Object> byDid(String did);

  @Select(
      "SELECT i.*,s.name FROM identities i LEFT JOIN software s ON s.id=i.id WHERE i.org=#{org}"
          + " ORDER BY i.created DESC")
  List<Map<String, Object>> list(long org);

  @Select(
      "SELECT r.*,k.address,k.public_hex FROM identity_revisions r JOIN signing_keys k ON"
          + " k.id=r.key_id WHERE r.identity_id=#{id} ORDER BY revision")
  List<Map<String, Object>> history(String id);

  @Insert(
      "INSERT INTO identities(id,did,kind,org,owner) VALUES(#{id},#{did},#{kind},#{org},#{owner})")
  void insert(Map<String, Object> row);

  @Update("UPDATE identities SET pending_operation=#{op} WHERE id=#{id}")
  void pending(@Param("id") String id, @Param("op") String op);

  @Insert(
      "INSERT INTO"
          + " identity_revisions(identity_id,revision,key_revision,key_id,document_hash,operation_id,state)"
          + " VALUES(#{id},#{revision},#{keyRevision},#{keyId},#{documentHash},#{operation},'PENDING')"
          + " ON DUPLICATE KEY UPDATE"
          + " key_revision=VALUES(key_revision),key_id=VALUES(key_id),document_hash=VALUES(document_hash),operation_id=VALUES(operation_id),state='PENDING'")
  void revision(Map<String, Object> row);

  @Update(
      "UPDATE identities SET"
          + " state=#{state},revision=#{revision},key_revision=#{keyRevision},document_hash=#{documentHash},key_id=#{keyId},pending_operation=NULL"
          + " WHERE id=#{id}")
  void apply(Map<String, Object> row);

  @Update("UPDATE identities SET pending_operation=NULL WHERE id=#{id}")
  void failed(String id);

  @Update(
      "UPDATE identity_revisions SET state=#{state} WHERE identity_id=#{id} AND"
          + " revision=#{revision}")
  void revisionState(
      @Param("id") String id, @Param("revision") long revision, @Param("state") String state);
}

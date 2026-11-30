package cn.trustledger.publication.adapter.persistence;

import cn.trustledger.publication.port.PublicationRepository;
import java.util.*;
import org.apache.ibatis.annotations.*;

@Mapper
public interface PublicationMapper extends PublicationRepository {
  @Select(
      "SELECT p.*,v.label,v.artifact_hash,v.software_id,v.filename,v.input_kind,s.name AS"
          + " software_name,s.owner,s.org,i.did FROM publications p JOIN versions v ON"
          + " v.id=p.version_id JOIN software s ON s.id=v.software_id JOIN identities i ON"
          + " i.id=s.id WHERE p.id=#{id}")
  Map<String, Object> get(String id);

  @Select("SELECT * FROM publications WHERE version_id=#{id}")
  Map<String, Object> byVersion(String id);

  @Select(
      "SELECT p.*,v.label,v.artifact_hash,v.input_kind,s.name AS software_name,s.owner,s.org,i.did"
          + " FROM publications p JOIN versions v ON v.id=p.version_id JOIN software s ON"
          + " s.id=v.software_id JOIN identities i ON i.id=s.id WHERE s.org=#{org} ORDER BY"
          + " p.created DESC")
  List<Map<String, Object>> list(long org);

  @Insert(
      "INSERT INTO"
          + " publications(id,version_id,run_id,state,release_key,signature,manifest,key_revision,identity_revision,pending_operation)"
          + " VALUES(#{id},#{version},#{run},'PENDING',#{releaseKey},#{signature},#{manifest},#{keyRevision},#{identityRevision},#{operation})")
  void insert(Map<String, Object> row);

  @Update(
      "UPDATE publications SET state='PENDING',release_key=#{releaseKey},signature=#{signature},"
          + "manifest=#{manifest},key_revision=#{keyRevision},identity_revision=#{identityRevision},"
          + "pending_operation=#{operation} WHERE id=#{id} AND run_id=#{run}"
          + " AND state='FAILED' AND pending_operation IS NULL")
  int retryFailed(Map<String, Object> row);

  @Update("UPDATE publications SET state=#{state},pending_operation=NULL WHERE id=#{id}")
  void state(@Param("id") String id, @Param("state") String state);

  @Update("UPDATE publications SET pending_operation=#{op},reason=#{reason} WHERE id=#{id}")
  void pending(@Param("id") String id, @Param("op") String op, @Param("reason") String reason);

  @Select(
      "SELECT COUNT(*) FROM publications p JOIN versions v ON v.id=p.version_id JOIN software s ON"
          + " s.id=v.software_id WHERE s.owner=#{owner} AND p.state='PENDING'")
  long pendingForOwner(String owner);
}

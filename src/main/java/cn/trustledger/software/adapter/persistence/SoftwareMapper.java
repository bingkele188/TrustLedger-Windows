package cn.trustledger.software.adapter.persistence;

import cn.trustledger.software.port.SoftwareRepository;
import java.util.*;
import org.apache.ibatis.annotations.*;

@Mapper
public interface SoftwareMapper extends SoftwareRepository {
  @Insert(
      "INSERT INTO software(id,org,owner,slug,name,ecosystem,description)"
          + " VALUES(#{id},#{org},#{owner},#{slug},#{name},#{ecosystem},#{description})")
  void insert(Map<String, Object> row);

  @Select(
      "SELECT s.*,i.did,i.state,i.revision,i.key_revision,i.pending_operation,(SELECT COUNT(*) FROM"
          + " versions v WHERE v.software_id=s.id) AS version_count FROM software s JOIN identities"
          + " i ON i.id=s.id WHERE s.org=#{org} AND (#{q}='' OR s.name LIKE CONCAT('%',#{q},'%') OR"
          + " s.slug LIKE CONCAT('%',#{q},'%')) ORDER BY s.created DESC LIMIT #{limit} OFFSET"
          + " #{offset}")
  List<Map<String, Object>> list(
      @Param("org") long org,
      @Param("q") String q,
      @Param("offset") int offset,
      @Param("limit") int limit);

  @Select(
      "SELECT"
          + " s.*,i.did,i.state,i.revision,i.key_revision,i.key_id,i.document_hash,i.pending_operation"
          + " FROM software s JOIN identities i ON i.id=s.id WHERE s.id=#{id}")
  Map<String, Object> get(String id);

  @Select(
      "SELECT v.*,(SELECT COUNT(*) FROM analyses a WHERE a.version_id=v.id) AS"
          + " analysis_count,p.state AS publication_state,p.id AS publication_id FROM versions v"
          + " LEFT JOIN publications p ON p.version_id=v.id WHERE v.software_id=#{id} ORDER BY"
          + " v.created DESC")
  List<Map<String, Object>> versions(String id);

  @Select(
      "SELECT v.*,s.org,s.owner,s.name AS software_name,s.ecosystem,i.did,i.state AS"
          + " identity_state,i.key_id,i.key_revision,i.revision AS identity_revision FROM versions"
          + " v JOIN software s ON s.id=v.software_id JOIN identities i ON i.id=s.id WHERE"
          + " v.id=#{id}")
  Map<String, Object> version(String id);

  @Insert(
      "INSERT INTO versions(id,software_id,label,artifact_hash,filename,input_kind)"
          + " VALUES(#{id},#{softwareId},#{label},#{hash},#{filename},#{kind})")
  void insertVersion(Map<String, Object> row);

  @Select("SELECT COUNT(*) FROM software WHERE org=#{org}")
  long count(long org);
}

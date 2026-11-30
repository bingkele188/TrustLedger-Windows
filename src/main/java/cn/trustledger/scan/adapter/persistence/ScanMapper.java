package cn.trustledger.scan.adapter.persistence;

import cn.trustledger.scan.port.ScanRepository;
import java.util.*;
import org.apache.ibatis.annotations.*;

@Mapper
public interface ScanMapper extends ScanRepository {
  @Insert(
      "INSERT INTO analyses(id,version_id,snapshot_id,owner)"
          + " VALUES(#{id},#{version},#{snapshot},#{owner})")
  void insert(Map<String, Object> r);

  @Select(
      "SELECT a.*,p.state AS publication_state,p.run_id AS publication_run_id,"
          + "v.software_id,v.label,v.artifact_hash,v.filename,v.input_kind,s.org,s.name"
          + " AS software_name FROM analyses a JOIN versions v ON v.id=a.version_id JOIN software s"
          + " ON s.id=v.software_id LEFT JOIN publications p ON p.version_id=v.id WHERE a.id=#{id}")
  Map<String, Object> get(String id);

  @Select(
      "SELECT a.*,v.software_id,v.label,v.artifact_hash,v.input_kind,s.org FROM analyses a JOIN"
          + " versions v ON v.id=a.version_id JOIN software s ON s.id=v.software_id WHERE"
          + " a.id=#{id} FOR UPDATE")
  Map<String, Object> lock(String id);

  @Select(
      "SELECT a.*,v.label,v.software_id,s.name AS software_name,s.org,j.state AS"
          + " job_state,j.attempts,j.error AS job_error FROM analyses a JOIN versions v ON"
          + " v.id=a.version_id JOIN software s ON s.id=v.software_id LEFT JOIN jobs j ON"
          + " j.kind='ANALYZE' AND j.entity=a.id WHERE s.org=#{org} AND (#{version}='' OR"
          + " a.version_id=#{version}) ORDER BY a.created DESC LIMIT 200")
  List<Map<String, Object>> list(@Param("org") long org, @Param("version") String version);

  @Update(
      "UPDATE analyses SET"
          + " spdx_hash=#{spdx},cdx_hash=#{cdx},report_hash=#{report},manifest_hash=#{manifest},component_count=#{componentCount},vulnerability_count=#{vulnerabilityCount},critical_count=#{criticalCount},sbom_millis=#{sbomMillis},scan_millis=#{scanMillis},summary=#{summary},state='EVIDENCE_PENDING',error=NULL"
          + " WHERE id=#{id}")
  void outputs(Map<String, Object> r);

  @Update("UPDATE analyses SET pending_operation=#{operation},state=#{state} WHERE id=#{id}")
  void pending(
      @Param("id") String id, @Param("operation") String operation, @Param("state") String state);

  @Update("UPDATE analyses SET state=#{state},pending_operation=NULL WHERE id=#{id}")
  void state(@Param("id") String id, @Param("state") String state);

  @Update("UPDATE analyses SET reviewer=#{reviewer},review_note=#{note} WHERE id=#{id}")
  void reviewed(
      @Param("id") String id, @Param("reviewer") String reviewer, @Param("note") String note);

  @Update("UPDATE analyses SET state='FAILED',error=#{error},pending_operation=NULL WHERE id=#{id}")
  void failed(@Param("id") String id, @Param("error") String error);

  @Insert(
      "INSERT INTO components(run_id,ref_id,purl,name,version,ecosystem,licenses)"
          + " VALUES(#{id},#{r.ref},#{r.purl},#{r.name},#{r.version},#{r.ecosystem},#{r.licenses})")
  void component(@Param("id") String id, @Param("r") Map<String, Object> r);

  @Insert(
      "INSERT IGNORE INTO dependencies(run_id,from_ref,to_ref,relation,heuristic)"
          + " VALUES(#{id},#{r.from},#{r.to},#{r.relation},#{r.heuristic})")
  void dependency(@Param("id") String id, @Param("r") Map<String, Object> r);

  @Insert(
      "INSERT INTO"
          + " findings(run_id,component_ref,component_name,component_version,source,vulnerability_id,severity,fix_versions,reference_url)"
          + " VALUES(#{id},#{r.ref},#{r.name},#{r.version},#{r.source},#{r.vulnerability},#{r.severity},#{r.fixes},#{r.url})")
  void finding(@Param("id") String id, @Param("r") Map<String, Object> r);

  @Select(
      "SELECT ref_id,purl,name,version,ecosystem,licenses FROM components WHERE run_id=#{id} ORDER"
          + " BY name")
  List<Map<String, Object>> components(String id);

  @Select("SELECT from_ref,to_ref,relation,heuristic FROM dependencies WHERE run_id=#{id}")
  List<Map<String, Object>> dependencies(String id);

  @Select(
      "SELECT * FROM findings WHERE run_id=#{id} ORDER BY"
          + " FIELD(severity,'Critical','High','Medium','Low','Negligible','Unknown'),vulnerability_id")
  List<Map<String, Object>> findings(String id);
}

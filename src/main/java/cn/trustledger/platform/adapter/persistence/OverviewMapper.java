package cn.trustledger.platform.adapter.persistence;

import cn.trustledger.platform.port.OverviewRepository;
import java.util.*;
import org.apache.ibatis.annotations.*;

@Mapper
public interface OverviewMapper extends OverviewRepository {
  @Select(
      "SELECT (SELECT COUNT(*) FROM software WHERE org=#{org}) AS software,(SELECT COUNT(*) FROM"
          + " identities WHERE org=#{org} AND state='ACTIVE') AS identities,(SELECT COUNT(*) FROM"
          + " analyses a JOIN versions v ON v.id=a.version_id JOIN software s ON s.id=v.software_id"
          + " WHERE s.org=#{org}) AS analyses,(SELECT COUNT(*) FROM publications p JOIN versions v"
          + " ON v.id=p.version_id JOIN software s ON s.id=v.software_id WHERE s.org=#{org} AND"
          + " p.state='ACTIVE') AS publications,(SELECT COUNT(*) FROM analyses a JOIN versions v ON"
          + " v.id=a.version_id JOIN software s ON s.id=v.software_id WHERE s.org=#{org} AND"
          + " a.state='RECORDED') AS reviews")
  Map<String, Object> counts(long org);

  @Select(
      "SELECT f.severity,COUNT(*) AS count FROM findings f JOIN analyses a ON a.id=f.run_id JOIN"
          + " versions v ON v.id=a.version_id JOIN software s ON s.id=v.software_id WHERE"
          + " s.org=#{org} GROUP BY f.severity")
  List<Map<String, Object>> severity(long org);

  @Select(
      "SELECT a.id,a.action,a.entity,a.result,a.created,u.username FROM audit a LEFT JOIN actors u"
          + " ON u.id=COALESCE(a.actor,(SELECT c.actor FROM chain_commands c WHERE"
          + " c.entity=a.entity AND c.actor IS NOT NULL ORDER BY c.created DESC LIMIT 1)) WHERE"
          + " u.org=#{org} ORDER BY a.id DESC LIMIT 8")
  List<Map<String, Object>> activity(long org);

  @Select("SELECT ecosystem,COUNT(*) AS count FROM software WHERE org=#{org} GROUP BY ecosystem")
  List<Map<String, Object>> ecosystems(long org);
}

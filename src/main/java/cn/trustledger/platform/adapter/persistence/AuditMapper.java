package cn.trustledger.platform.adapter.persistence;

import cn.trustledger.platform.port.AuditLog;
import org.apache.ibatis.annotations.*;

@Mapper
public interface AuditMapper extends AuditLog {
  @Insert(
      "INSERT INTO audit(actor,action,entity,result,detail)"
          + " VALUES(#{actor},#{action},#{entity},#{result},#{detail})")
  void add(
      @Param("actor") String actor,
      @Param("action") String action,
      @Param("entity") String entity,
      @Param("result") String result,
      @Param("detail") String detail);
}

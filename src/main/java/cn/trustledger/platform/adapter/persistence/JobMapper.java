package cn.trustledger.platform.adapter.persistence;

import java.util.*;
import org.apache.ibatis.annotations.*;

@Mapper
public interface JobMapper extends cn.trustledger.platform.port.JobRepository {
  @Insert("INSERT INTO jobs(id,kind,entity) VALUES(#{id},#{kind},#{entity})")
  void enqueue(@Param("id") String id, @Param("kind") String kind, @Param("entity") String entity);

  @Select(
      "SELECT * FROM jobs WHERE state='QUEUED' AND available_at<=CURRENT_TIMESTAMP(6) OR"
          + " state='RUNNING' AND lease_until<CURRENT_TIMESTAMP(6) ORDER BY created LIMIT 1 FOR"
          + " UPDATE SKIP LOCKED")
  Map<String, Object> claim();

  @Update(
      "UPDATE jobs SET"
          + " state='RUNNING',attempts=attempts+1,worker=#{worker},fence=fence+1,lease_until=TIMESTAMPADD(SECOND,30,CURRENT_TIMESTAMP(6))"
          + " WHERE id=#{id}")
  void lease(@Param("id") String id, @Param("worker") String worker);

  @Select("SELECT * FROM jobs WHERE id=#{id} FOR UPDATE")
  Map<String, Object> lock(String id);

  @Update(
      "UPDATE jobs SET lease_until=TIMESTAMPADD(SECOND,30,CURRENT_TIMESTAMP(6)) WHERE id=#{id} AND"
          + " state='RUNNING' AND worker=#{worker} AND fence=#{fence} AND"
          + " lease_until>=CURRENT_TIMESTAMP(6)")
  int heartbeat(@Param("id") String id, @Param("worker") String worker, @Param("fence") long fence);

  @Select(
      "SELECT COUNT(*) FROM jobs WHERE id=#{id} AND state='RUNNING' AND worker=#{worker} AND"
          + " fence=#{fence} AND lease_until>=CURRENT_TIMESTAMP(6)")
  int owns(@Param("id") String id, @Param("worker") String worker, @Param("fence") long fence);

  @Update(
      "UPDATE jobs SET"
          + " state=#{state},error=#{error},lease_until=NULL,available_at=TIMESTAMPADD(SECOND,#{delay},CURRENT_TIMESTAMP(6))"
          + " WHERE id=#{id} AND state='RUNNING' AND fence=#{fence}")
  int finish(
      @Param("id") String id,
      @Param("fence") long fence,
      @Param("state") String state,
      @Param("error") String error,
      @Param("delay") int delay);

  @Select(
      "SELECT id,kind,entity,state,attempts,max_attempts,fence,lease_until,error,created,updated"
          + " FROM jobs ORDER BY created DESC LIMIT 200")
  List<Map<String, Object>> list();

  @Select("SELECT COUNT(*) FROM jobs WHERE kind=#{kind} AND state IN ('QUEUED','RUNNING')")
  int pending(String kind);

  @Update(
      "UPDATE jobs SET state='QUEUED',attempts=0,error=NULL,available_at=CURRENT_TIMESTAMP(6) WHERE"
          + " id=#{id} AND state='FAILED'")
  int retry(String id);
}

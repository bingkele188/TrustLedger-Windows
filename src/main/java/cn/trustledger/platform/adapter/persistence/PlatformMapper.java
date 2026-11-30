package cn.trustledger.platform.adapter.persistence;

import java.util.*;
import org.apache.ibatis.annotations.*;

@Mapper
public interface PlatformMapper extends cn.trustledger.platform.port.PlatformRepository {
  @Select("SELECT name FROM system_locks WHERE name=#{name} FOR UPDATE")
  String lockSystem(String name);

  @Select("SELECT value FROM settings WHERE name=#{name}")
  String setting(String name);

  @Insert(
      "INSERT INTO settings(name,value) VALUES(#{name},#{value}) ON DUPLICATE KEY UPDATE"
          + " value=#{value}")
  void settingPut(@Param("name") String name, @Param("value") String value);

  @Select("SELECT * FROM chain_commands WHERE id=#{id} FOR UPDATE")
  Map<String, Object> commandLock(String id);

  @Select(
      "SELECT * FROM chain_commands WHERE state IN ('NEW','UNKNOWN') AND"
          + " available_at<=CURRENT_TIMESTAMP(6) OR state='SENDING' AND"
          + " lease_until<CURRENT_TIMESTAMP(6) ORDER BY created LIMIT 1 FOR UPDATE SKIP LOCKED")
  Map<String, Object> claimCommand();

  @Update(
      "UPDATE chain_commands SET"
          + " state='SENDING',worker=#{worker},lease_until=TIMESTAMPADD(SECOND,60,CURRENT_TIMESTAMP(6)),attempts=attempts+1,fence=fence+1"
          + " WHERE id=#{id}")
  void leaseCommand(@Param("id") String id, @Param("worker") String worker);

  @Insert(
      "INSERT INTO"
          + " chain_commands(id,operation_hash,kind,entity,actor,contract_name,method,args,projection)"
          + " VALUES(#{id},#{operation_hash},#{kind},#{entity},#{actor},#{contract_name},#{method},#{args},#{projection})")
  void enqueue(Map<String, Object> input);

  @Update(
      "UPDATE chain_commands SET"
          + " state=#{state},tx_hash=#{tx},block_number=#{block},error=#{error},lease_until=NULL,available_at=TIMESTAMPADD(SECOND,#{delay},CURRENT_TIMESTAMP(6))"
          + " WHERE id=#{id} AND fence=#{fence} AND state='SENDING'")
  int finish(
      @Param("id") String id,
      @Param("fence") long fence,
      @Param("state") String state,
      @Param("tx") String tx,
      @Param("block") Long block,
      @Param("error") String error,
      @Param("delay") int delay);

  @Select("SELECT * FROM chain_commands WHERE operation_hash=#{op}")
  Map<String, Object> commandByOperation(String op);

  @Select("SELECT next_block FROM chain_cursors WHERE network=#{network} AND group_id='group0'")
  Long cursor(String network);

  @Insert(
      "INSERT IGNORE INTO chain_cursors(network,group_id,next_block) VALUES(#{network},'group0',0)")
  void cursorInit(String network);

  @Update(
      "UPDATE chain_cursors SET next_block=#{next} WHERE network=#{network} AND group_id='group0'"
          + " AND next_block=#{expected}")
  int advance(
      @Param("network") String network, @Param("expected") long expected, @Param("next") long next);

  @Insert(
      "INSERT IGNORE INTO"
          + " chain_events(network,group_id,tx_hash,log_ordinal,contract_address,block_number,topics,data,operation_hash)"
          + " VALUES(#{network},'group0',#{tx},#{ordinal},#{contract},#{block},#{topics},#{data},#{op})")
  void event(Map<String, Object> input);

  @Update(
      "UPDATE chain_commands SET"
          + " state='CONFIRMED',tx_hash=#{tx},block_number=#{block},error=NULL,lease_until=NULL"
          + " WHERE id=#{id}")
  void reconciled(@Param("id") String id, @Param("tx") String tx, @Param("block") long block);

  @Select(
      "SELECT id,kind,entity,state,attempts,tx_hash,block_number,error,created,updated FROM"
          + " chain_commands ORDER BY created DESC LIMIT 200")
  List<Map<String, Object>> commands();

  @Select(
      "SELECT id,actor,action,entity,result,detail,created FROM audit ORDER BY id DESC LIMIT 200")
  List<Map<String, Object>> audits();

  @Select("SELECT network,group_id,next_block FROM chain_cursors")
  List<Map<String, Object>> cursors();

  @Select(
      "SELECT"
          + " network,group_id,tx_hash,log_ordinal,contract_address,block_number,topics,operation_hash"
          + " FROM chain_events ORDER BY block_number DESC,log_ordinal LIMIT 200")
  List<Map<String, Object>> events();

  @Update(
      "UPDATE chain_commands SET state='UNKNOWN',available_at=CURRENT_TIMESTAMP(6) WHERE id=#{id}"
          + " AND state IN ('UNKNOWN','FAILED')")
  int retry(String id);

  @Update("UPDATE chain_cursors SET next_block=0 WHERE network=#{network} AND group_id='group0'")
  void rewindCursor(String network);
}

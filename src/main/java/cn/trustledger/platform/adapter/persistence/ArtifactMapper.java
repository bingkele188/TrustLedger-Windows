package cn.trustledger.platform.adapter.persistence;

import org.apache.ibatis.annotations.*;

@Mapper
public interface ArtifactMapper {
  @Insert("INSERT IGNORE INTO artifacts(hash,size,media_type) VALUES(#{hash},#{size},#{type})")
  void insert(@Param("hash") String hash, @Param("size") long size, @Param("type") String type);
}

package cn.trustledger.platform.adapter.persistence;

import java.util.Map;
import org.apache.ibatis.annotations.*;

@Mapper
public interface KeyMapper {
  @Insert(
      "INSERT INTO signing_keys(id,address,public_hex,ciphertext)"
          + " VALUES(#{id},#{address},#{publicHex},#{ciphertext})")
  void insert(
      @Param("id") String id,
      @Param("address") String address,
      @Param("publicHex") String publicHex,
      @Param("ciphertext") String ciphertext);

  @Select("SELECT * FROM signing_keys WHERE id=#{id}")
  Map<String, Object> get(String id);

  @Select("SELECT COUNT(*) FROM signing_keys")
  long count();
}

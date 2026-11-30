package cn.trustledger.platform.application;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.*;
import java.util.*;

public final class Json {
  public static final ObjectMapper M = new ObjectMapper().findAndRegisterModules();

  private Json() {}

  public static String write(Object o) {
    try {
      return M.writeValueAsString(o);
    } catch (Exception e) {
      throw new IllegalArgumentException("JSON编码失败", e);
    }
  }

  public static JsonNode tree(String s) {
    try {
      return M.readTree(s);
    } catch (Exception e) {
      throw new IllegalArgumentException("JSON格式无效", e);
    }
  }

  public static Map<String, Object> map(String s) {
    try {
      return M.readValue(s, new TypeReference<LinkedHashMap<String, Object>>() {});
    } catch (Exception e) {
      throw new IllegalArgumentException("JSON格式无效", e);
    }
  }

  public static String str(Map<String, ?> m, String k) {
    return Objects.toString(m.get(k), "");
  }
}

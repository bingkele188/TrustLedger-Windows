package cn.trustledger.iam.domain;

import cn.trustledger.platform.domain.Problem;
import java.io.Serializable;
import java.util.*;

public record Actor(
    String id,
    String username,
    String role,
    long org,
    String keyId,
    boolean enabled,
    String chainStatus,
    String address)
    implements Serializable {
  public void requireRole(String... roles) {
    Problem.require(enabled && Arrays.asList(roles).contains(role), 403, "当前角色无此操作权限");
  }

  public void requireOwner(Map<String, Object> row) {
    Problem.require(
        row != null && ((Number) row.get("org")).longValue() == org, 404, "记录不存在或无访问权限");
    Problem.require(id.equals(row.get("owner")), 403, "仅记录所有者可操作");
  }

  public void requireReady() {
    Problem.require("CONFIRMED".equals(chainStatus), 409, "账户链上授权尚待确认");
  }
}

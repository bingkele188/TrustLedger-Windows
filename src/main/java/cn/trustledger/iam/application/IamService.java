package cn.trustledger.iam.application;

import cn.trustledger.iam.domain.Actor;
import cn.trustledger.iam.port.IamRepository;
import cn.trustledger.platform.domain.Problem;
import cn.trustledger.platform.port.*;
import java.util.*;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class IamService {
  private final IamRepository rows;
  private final PasswordEncoder passwords;
  private final KeyVault keys;
  private final ChainCommands commands;
  private final AuditLog audit;

  public IamService(IamRepository r, PasswordEncoder p, KeyVault k, ChainCommands c, AuditLog a) {
    rows = r;
    passwords = p;
    keys = k;
    commands = c;
    audit = a;
  }

  public boolean setupRequired() {
    return rows.count() == 0;
  }

  public Actor actor(String id) {
    Actor a = rows.actor(id);
    Problem.require(a != null && a.enabled(), 401, "请重新登录");
    return a;
  }

  public Map<String, Object> credentials(String username) {
    return rows.credentials(username);
  }

  @Transactional
  public synchronized Actor setup(String username, String password, String organization) {
    rows.lockSetup();
    Problem.require(rows.count() == 0, 409, "管理员已经设置");
    Map<String, Object> org = new HashMap<>();
    Problem.require(
        organization != null && !organization.isBlank() && organization.length() <= 100,
        400,
        "请输入组织名称");
    org.put("name", organization);
    rows.organization(org);
    return create(username, password, "ADMIN", ((Number) org.get("id")).longValue());
  }

  @Transactional
  public Actor createUser(Actor caller, String username, String password, String role, Long org) {
    caller.requireRole("ADMIN");
    long target = org == null ? caller.org() : org;
    Problem.require(rows.organizationById(target) != null, 400, "组织不存在");
    return create(username, password, role, target);
  }

  private Actor create(String username, String password, String role, long org) {
    Problem.require(
        username != null && username.matches("[a-zA-Z0-9_-]{3,48}"), 400, "用户名应为3—48位字母、数字或下划线");
    Problem.require(
        password != null
            && password.length() >= 10
            && password.getBytes(java.nio.charset.StandardCharsets.UTF_8).length <= 72,
        400,
        "密码至少10位，UTF-8编码不超过72字节");
    Problem.require(
        role != null && List.of("ADMIN", "PUBLISHER", "REVIEWER", "READER").contains(role),
        400,
        "角色无效");
    KeyVault.Key key = keys.create();
    String id = UUID.randomUUID().toString();
    rows.insert(
        Map.of(
            "id",
            id,
            "username",
            username,
            "passwordHash",
            passwords.encode(password),
            "role",
            role,
            "org",
            org,
            "keyId",
            key.id()));
    commands.enqueue(
        "MEMBER",
        id,
        null,
        "OrganizationRegistry",
        "setMember",
        List.of(
            "a:" + key.address(),
            "i:" + org,
            "i:" + (List.of("ADMIN", "PUBLISHER", "REVIEWER", "READER").indexOf(role) + 1)),
        Map.of());
    audit.add(null, "CREATE_USER", id, "PENDING", role);
    return rows.actor(id);
  }

  @Transactional
  public Map<String, Object> createOrganization(Actor caller, String name) {
    caller.requireRole("ADMIN");
    Problem.require(name != null && !name.isBlank() && name.length() <= 100, 400, "组织名称无效");
    Map<String, Object> m = new HashMap<>();
    m.put("name", name);
    rows.organization(m);
    return m;
  }

  public List<Map<String, Object>> users(Actor actor) {
    actor.requireRole("ADMIN");
    return rows.users(actor.org());
  }

  public List<Map<String, Object>> organizations(Actor actor) {
    actor.requireRole("ADMIN");
    return rows.organizations();
  }
}

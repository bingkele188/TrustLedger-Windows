package cn.trustledger.iam.api;

import cn.trustledger.iam.application.IamService;
import cn.trustledger.iam.domain.Actor;
import cn.trustledger.platform.domain.Problem;
import jakarta.servlet.http.*;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.*;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.authentication.session.SessionAuthenticationStrategy;
import org.springframework.security.web.context.SecurityContextRepository;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api")
public class SessionController {
  private final IamService iam;
  private final PasswordEncoder passwords;
  private final SessionAuthenticationStrategy strategy;
  private final SecurityContextRepository repository;
  private final Map<String, long[]> failures = new ConcurrentHashMap<>();

  public SessionController(
      IamService i,
      PasswordEncoder p,
      SessionAuthenticationStrategy s,
      SecurityContextRepository r) {
    iam = i;
    passwords = p;
    strategy = s;
    repository = r;
  }

  public record Setup(String username, String password, String organization) {}

  public record Login(String username, String password) {}

  public record NewUser(String username, String password, String role, Long org) {}

  @GetMapping("/csrf")
  public Map<String, Object> csrf(CsrfToken token) {
    return Map.of("header", token.getHeaderName(), "token", token.getToken());
  }

  @GetMapping("/session")
  public Map<String, Object> session(Authentication auth) {
    Map<String, Object> m = new LinkedHashMap<>();
    m.put("setupRequired", iam.setupRequired());
    m.put("user", auth == null ? null : iam.actor(auth.getName()));
    return m;
  }

  @PostMapping("/setup")
  public Actor setup(@RequestBody Setup s) {
    return iam.setup(s.username(), s.password(), s.organization());
  }

  @PostMapping("/login")
  public Actor login(
      @RequestBody Login input, HttpServletRequest request, HttpServletResponse response) {
    String bucket = request.getRemoteAddr();
    long now = System.currentTimeMillis();
    long[] f = failures.computeIfAbsent(bucket, k -> new long[] {0, now});
    synchronized (f) {
      if (now - f[1] > 60000) {
        f[0] = 0;
        f[1] = now;
      }
      Problem.require(f[0] < 10, 429, "登录尝试过多，请一分钟后再试");
      f[0]++;
    }
    Map<String, Object> row = iam.credentials(input.username());
    boolean valid =
        row != null
            && input.password() != null
            && passwords.matches(input.password(), row.get("password_hash").toString());
    Problem.require(valid, 401, "用户名或密码错误");
    Actor actor = iam.actor(row.get("id").toString());
    failures.remove(bucket);
    var auth =
        UsernamePasswordAuthenticationToken.authenticated(
            actor.id(), null, List.of(new SimpleGrantedAuthority("ROLE_" + actor.role())));
    strategy.onAuthentication(auth, request, response);
    var context = SecurityContextHolder.createEmptyContext();
    context.setAuthentication(auth);
    SecurityContextHolder.setContext(context);
    repository.saveContext(context, request, response);
    return actor;
  }

  @GetMapping("/users")
  public Object users(Authentication a) {
    return iam.users(iam.actor(a.getName()));
  }

  @PostMapping("/users")
  public Actor create(Authentication a, @RequestBody NewUser u) {
    return iam.createUser(iam.actor(a.getName()), u.username(), u.password(), u.role(), u.org());
  }

  @GetMapping("/organizations")
  public Object organizations(Authentication a) {
    return iam.organizations(iam.actor(a.getName()));
  }

  @PostMapping("/organizations")
  public Object organization(Authentication a, @RequestBody Map<String, String> b) {
    return iam.createOrganization(iam.actor(a.getName()), b.get("name"));
  }
}

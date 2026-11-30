package cn.trustledger.software.application;

import cn.trustledger.iam.domain.Actor;
import cn.trustledger.identity.application.IdentityService;
import cn.trustledger.platform.application.Json;
import cn.trustledger.platform.domain.Problem;
import cn.trustledger.platform.port.*;
import cn.trustledger.software.port.SoftwareRepository;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class SoftwareService {
  private final cn.trustledger.sbom.port.SbomValidation schemas;
  private final SoftwareRepository rows;
  private final IdentityService identity;
  private final Artifacts files;
  private final AuditLog audit;

  public SoftwareService(
      SoftwareRepository r,
      IdentityService i,
      Artifacts f,
      AuditLog a,
      cn.trustledger.sbom.port.SbomValidation schemas) {
    this.schemas = schemas;
    rows = r;
    identity = i;
    files = f;
    audit = a;
  }

  @Transactional
  public Map<String, Object> create(
      Actor a, String name, String slug, String ecosystem, String description) {
    a.requireRole("ADMIN", "PUBLISHER");
    a.requireReady();
    Problem.require(
        name != null
            && !name.isBlank()
            && name.length() <= 100
            && slug != null
            && slug.matches("[a-z][a-z0-9-]{2,47}")
            && ecosystem != null
            && List.of("Java", "Node.js").contains(ecosystem),
        400,
        "请填写名称、3—48位英文标识和支持的技术生态");
    Problem.require(description != null && description.length() <= 500, 400, "说明最多500字");
    String id = UUID.randomUUID().toString();
    identity.createSoftware(a, id, name, description);
    rows.insert(
        Map.of(
            "id",
            id,
            "org",
            a.org(),
            "owner",
            a.id(),
            "name",
            name,
            "slug",
            slug,
            "ecosystem",
            ecosystem,
            "description",
            description));
    return rows.get(id);
  }

  public Map<String, Object> access(Actor a, String id, boolean write) {
    var row = rows.get(id);
    Problem.require(
        row != null && ((Number) row.get("org")).longValue() == a.org(), 404, "软件不存在或无访问权限");
    if (write) a.requireOwner(row);
    return row;
  }

  public Map<String, Object> version(Actor a, String id, boolean write) {
    var row = rows.version(id);
    Problem.require(
        row != null && ((Number) row.get("org")).longValue() == a.org(), 404, "版本不存在或无访问权限");
    if (write) a.requireOwner(row);
    return row;
  }

  public Map<String, Object> get(Actor a, String id) {
    Map<String, Object> r = new LinkedHashMap<>(access(a, id, false));
    r.put("versions", rows.versions(id));
    return r;
  }

  public Object list(Actor a, String q, int page, int size) {
    Problem.require(page >= 1 && page <= 10000 && size >= 1 && size <= 100, 400, "分页范围无效");
    return Map.of(
        "items",
        rows.list(a.org(), q, (page - 1) * size, size),
        "total",
        rows.count(a.org()),
        "page",
        page);
  }

  @Transactional
  public Map<String, Object> upload(
      Actor a, String id, String label, String filename, String kind, byte[] bytes) {
    a.requireRole("ADMIN", "PUBLISHER");
    a.requireReady();
    var row = access(a, id, true);
    Problem.require(
        "ACTIVE".equals(row.get("state")) && row.get("pending_operation") == null,
        409,
        "请等待身份操作确认");
    Problem.require(
        label != null && label.matches("[A-Za-z0-9][A-Za-z0-9._+-]{0,63}"), 400, "版本号格式无效");
    Problem.require(bytes.length > 0 && bytes.length <= 32 * 1024 * 1024, 400, "文件必须在32MB以内");
    Problem.require(List.of("ZIP", "SBOM").contains(kind), 400, "文件类型无效");
    String name =
        filename == null
            ? "upload"
            : java.nio.file.Path.of(filename.replace('\\', '/')).getFileName().toString();
    Problem.require(name.length() <= 180, 400, "文件名过长");
    if (kind.equals("ZIP")) {
      Problem.require(
          name.toLowerCase().endsWith(".zip")
              && bytes.length >= 22
              && bytes[0] == 'P'
              && bytes[1] == 'K',
          400,
          "请上传ZIP源码包或JAR合集");
    } else {
      schemas.validate(bytes);
      var n = Json.tree(new String(bytes, java.nio.charset.StandardCharsets.UTF_8));
      Problem.require(
          n.path("spdxVersion").asText().startsWith("SPDX-2.")
              || "CycloneDX".equals(n.path("bomFormat").asText()),
          400,
          "仅支持 SPDX 2.x JSON 或 CycloneDX JSON");
    }
    String hash = files.put(bytes, kind.equals("ZIP") ? "application/zip" : "application/json"),
        version = UUID.randomUUID().toString();
    rows.insertVersion(
        Map.of(
            "id",
            version,
            "softwareId",
            id,
            "label",
            label,
            "hash",
            hash,
            "filename",
            name,
            "kind",
            kind));
    audit.add(a.id(), "UPLOAD_VERSION", version, "SAVED", hash);
    return rows.version(version);
  }
}

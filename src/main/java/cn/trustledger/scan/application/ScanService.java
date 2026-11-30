package cn.trustledger.scan.application;

import cn.trustledger.iam.domain.Actor;
import cn.trustledger.platform.application.*;
import cn.trustledger.platform.domain.*;
import cn.trustledger.platform.port.*;
import cn.trustledger.sbom.domain.SbomNormalizer;
import cn.trustledger.scan.port.*;
import cn.trustledger.software.application.SoftwareService;
import cn.trustledger.software.port.SoftwareRepository;
import cn.trustledger.vulnerability.application.VulnerabilityService;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ScanService implements JobHandler, ChainProjection {
  private final cn.trustledger.sbom.port.SbomValidation schemas;
  private final ScanRepository rows;
  private final SoftwareService software;
  private final SoftwareRepository versions;
  private final VulnerabilityService vulnerabilities;
  private final Artifacts artifacts;
  private final AnalysisEngine engine;
  private final Jobs jobs;
  private final ChainCommands commands;
  private final AuditLog audit;

  public ScanService(
      ScanRepository r,
      SoftwareService s,
      SoftwareRepository v,
      VulnerabilityService vul,
      Artifacts f,
      AnalysisEngine e,
      Jobs j,
      ChainCommands c,
      AuditLog log,
      cn.trustledger.sbom.port.SbomValidation schemas) {
    this.schemas = schemas;
    rows = r;
    software = s;
    versions = v;
    vulnerabilities = vul;
    artifacts = f;
    engine = e;
    jobs = j;
    commands = c;
    audit = log;
  }

  @Transactional
  public Map<String, Object> uploadAndAnalyze(
      Actor a, String id, String label, String filename, String kind, byte[] input) {
    vulnerabilities.active();
    var v = software.upload(a, id, label, filename, kind, input);
    return Map.of("version", v, "analysis", rescan(a, v.get("id").toString()));
  }

  @Transactional
  public Map<String, Object> rescan(Actor a, String version) {
    a.requireRole("ADMIN", "PUBLISHER");
    a.requireReady();
    var v = software.version(a, version, true);
    Problem.require("ACTIVE".equals(v.get("identity_state")), 409, "软件身份已停用");
    var snapshot = vulnerabilities.active();
    String id = UUID.randomUUID().toString();
    rows.insert(
        Map.of("id", id, "version", version, "snapshot", snapshot.get("id"), "owner", a.id()));
    String job = jobs.enqueue(kind(), id);
    return Map.of("id", id, "job", job, "state", "QUEUED");
  }

  public String kind() {
    return "ANALYZE";
  }

  public Map<String, Object> execute(String id, Runnable check) throws Exception {
    var run = rows.get(id);
    var v = versions.version(run.get("version_id").toString());
    var snapshot = vulnerabilities.snapshot(run.get("snapshot_id").toString());
    var cache = vulnerabilities.cache(snapshot.get("id").toString());
    if (!Processes.hashFile(cache.resolve("6/vulnerability.db")).equals(snapshot.get("digest")))
      throw new PermanentFailure("漏洞库快照摘要不符");
    var product =
        engine.analyze(id, v, artifacts.read(v.get("artifact_hash").toString()), cache, check);
    long schemaStarted = System.nanoTime();
    schemas.validate(product.spdx());
    schemas.validate(product.cyclonedx());
    long schemaMillis = (System.nanoTime() - schemaStarted) / 1000000;
    Map<String, Object> result = new LinkedHashMap<>(product.summary());
    result.put("schemaMillis", schemaMillis);
    result.put("id", id);
    result.put("spdx", artifacts.put(product.spdx(), "application/spdx+json"));
    result.put("cdx", artifacts.put(product.cyclonedx(), "application/vnd.cyclonedx+json"));
    result.put("report", artifacts.put(product.report(), "application/json"));
    Map<String, Object> manifest = new LinkedHashMap<>(product.summary());
    manifest.put("schemaMillis", schemaMillis);
    manifest.put(
        "schemaValidation",
        "Official bundled SPDX 2.3 and CycloneDX 1.7 schemas; format assertions enabled");
    manifest.put("runId", id);
    manifest.put("artifact", v.get("artifact_hash"));
    manifest.put("spdx", result.get("spdx"));
    manifest.put("cyclonedx", result.get("cdx"));
    manifest.put("report", result.get("report"));
    manifest.put("snapshot", snapshot.get("digest"));
    manifest.put("snapshotBuilt", snapshot.get("built"));
    result.put(
        "manifest",
        artifacts.put(Json.write(manifest).getBytes(StandardCharsets.UTF_8), "application/json"));
    result.put("summary", Json.write(manifest));
    return result;
  }

  public void complete(String id, Map<String, Object> r) {
    var run = rows.get(id);
    var inventory =
        new SbomNormalizer()
            .cyclonedx(
                Json.tree(
                    new String(artifacts.read(r.get("cdx").toString()), StandardCharsets.UTF_8)));
    Problem.require(!inventory.components().isEmpty(), 400, "没有组件的SBOM不能形成扫描结论");
    for (var c : inventory.components()) rows.component(id, c);
    for (var d : inventory.dependencies()) rows.dependency(id, d);
    var report =
        Json.tree(new String(artifacts.read(r.get("report").toString()), StandardCharsets.UTF_8));
    Set<String> ids = new HashSet<>();
    int critical = 0;
    for (var match : report.path("matches")) {
      var v = match.path("vulnerability");
      var a = match.path("artifact");
      String vulnerability = v.path("id").asText(),
          source = v.path("dataSource").asText(v.path("namespace").asText());
      ids.add(vulnerability);
      String severity = v.path("severity").asText("Unknown");
      if (severity.equalsIgnoreCase("Critical")) critical++;
      Map<String, Object> f = new HashMap<>();
      f.put("ref", a.path("id").asText());
      f.put("name", a.path("name").asText());
      f.put("version", a.path("version").asText());
      f.put("source", source.length() > 100 ? source.substring(0, 100) : source);
      f.put("vulnerability", vulnerability);
      f.put("severity", severity);
      f.put("fixes", v.path("fix").path("versions").toString());
      f.put("url", v.path("dataSource").asText());
      rows.finding(id, f);
    }
    r.put("componentCount", inventory.components().size());
    r.put("vulnerabilityCount", ids.size());
    r.put("criticalCount", critical);
    rows.outputs(r);
    String op =
        commands.enqueue(
            "EVIDENCE_RECORD",
            id,
            run.get("owner").toString(),
            "ScanEvidenceRegistry",
            "record",
            List.of(
                "h:" + Digests.sha256(id),
                "h:" + Digests.sha256(run.get("software_id").toString()),
                "h:" + Digests.sha256(run.get("label").toString()),
                "h:" + run.get("artifact_hash"),
                "h:" + r.get("manifest"),
                "h:" + r.get("report"),
                "h:" + vulnerabilities.snapshot(run.get("snapshot_id").toString()).get("digest")),
            Map.of());
    rows.pending(id, op, "EVIDENCE_PENDING");
    audit.add(run.get("owner").toString(), "ANALYSIS_COMPLETE", id, "PENDING", op);
  }

  public void failed(String id, String reason) {
    rows.failed(id, reason);
  }

  public Map<String, Object> access(Actor a, String id) {
    var r = rows.get(id);
    Problem.require(
        r != null && ((Number) r.get("org")).longValue() == a.org(), 404, "分析记录不存在或无访问权限");
    return r;
  }

  public Object list(Actor a, String version) {
    return rows.list(a.org(), version);
  }

  public Map<String, Object> detail(Actor a, String id) {
    var r = new LinkedHashMap<>(access(a, id));
    r.put("components", rows.components(id));
    r.put("dependencies", rows.dependencies(id));
    r.put("findings", rows.findings(id));
    r.put("snapshot", vulnerabilities.snapshot(r.get("snapshot_id").toString()));
    if (r.get("summary") != null) r.put("summary", Json.tree(r.get("summary").toString()));
    return r;
  }

  @Transactional
  public Map<String, Object> review(Actor a, String id, boolean approve, String note) {
    a.requireRole("ADMIN", "REVIEWER");
    a.requireReady();
    var r = rows.lock(id);
    Problem.require(r != null && ((Number) r.get("org")).longValue() == a.org(), 404, "分析不存在");
    Problem.require(!a.id().equals(r.get("owner")), 403, "发布者不能审核自己的分析");
    Problem.require(
        "RECORDED".equals(r.get("state")) && r.get("pending_operation") == null,
        409,
        "仅待审核的链上证据可审核");
    Problem.require(note != null && !note.isBlank() && note.length() <= 500, 400, "请填写1—500字审核意见");
    for (String field : List.of("spdx_hash", "cdx_hash", "report_hash", "manifest_hash"))
      artifacts.read(r.get(field).toString());
    String op =
        commands.enqueue(
            "EVIDENCE_REVIEW",
            id,
            a.id(),
            "ScanEvidenceRegistry",
            "review",
            List.of("h:" + Digests.sha256(id), "z:" + approve),
            Map.of("approved", approve, "reviewer", a.id(), "note", note));
    rows.pending(id, op, "REVIEW_PENDING");
    return Map.of("operation", op, "state", "PENDING");
  }

  public byte[] file(Actor a, String id, String type) {
    var r = access(a, id);
    String field =
        switch (type) {
          case "spdx" -> "spdx_hash";
          case "cyclonedx" -> "cdx_hash";
          case "report" -> "report_hash";
          case "manifest" -> "manifest_hash";
          case "original" -> "artifact_hash";
          default -> throw new Problem(404, "文件类型不存在");
        };
    Problem.require(r.get(field) != null, 409, "文件尚未生成");
    return artifacts.read(r.get(field).toString());
  }

  public boolean supports(String kind) {
    return kind.startsWith("EVIDENCE_");
  }

  public void confirmed(String kind, String id, Map<String, Object> p) {
    if (kind.equals("EVIDENCE_RECORD")) rows.state(id, "RECORDED");
    else {
      rows.reviewed(id, p.get("reviewer").toString(), p.get("note").toString());
      rows.state(id, Boolean.TRUE.equals(p.get("approved")) ? "APPROVED" : "REJECTED");
    }
  }

  public void failed(String kind, String id, String reason) {
    if (kind.equals("EVIDENCE_REVIEW")) rows.state(id, "RECORDED");
    else rows.failed(id, reason);
  }
}

package cn.trustledger.publication.application;

import cn.trustledger.iam.domain.Actor;
import cn.trustledger.identity.application.IdentityService;
import cn.trustledger.identity.port.IdentityRepository;
import cn.trustledger.platform.application.Json;
import cn.trustledger.platform.domain.*;
import cn.trustledger.platform.port.*;
import cn.trustledger.publication.port.PublicationRepository;
import cn.trustledger.scan.application.ScanService;
import cn.trustledger.software.application.SoftwareService;
import java.time.Duration;
import java.time.Instant;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PublicationService implements ChainProjection {
  private final cn.trustledger.iam.port.IamRepository iam;
  private final PublicationRepository rows;
  private final ScanService scans;
  private final SoftwareService software;
  private final IdentityRepository identities;
  private final Blockchain chain;
  private final KeyVault keys;
  private final ChainCommands commands;
  private final Artifacts artifacts;
  private final AuditLog audit;

  public PublicationService(
      PublicationRepository r,
      ScanService s,
      SoftwareService sw,
      IdentityRepository i,
      Blockchain c,
      KeyVault k,
      ChainCommands co,
      Artifacts a,
      AuditLog log,
      cn.trustledger.iam.port.IamRepository iam) {
    this.iam = iam;
    rows = r;
    scans = s;
    software = sw;
    identities = i;
    chain = c;
    keys = k;
    commands = co;
    artifacts = a;
    audit = log;
  }

  @Transactional
  public Map<String, Object> publish(Actor a, String runId) {
    a.requireRole("ADMIN", "PUBLISHER");
    a.requireReady();
    iam.lockPublisher(a.id());
    var run = scans.access(a, runId);
    var version = software.version(a, run.get("version_id").toString(), true);
    var identity = identities.lock(version.get("software_id").toString());
    Problem.require(
        "APPROVED".equals(run.get("state"))
            && "ACTIVE".equals(identity.get("state"))
            && identity.get("pending_operation") == null,
        409,
        "需要有效身份和独立审核通过的分析");
    var previous = rows.byVersion(version.get("id").toString());
    Problem.require(
        previous == null || ("FAILED".equals(previous.get("state"))
            && previous.get("pending_operation") == null && runId.equals(previous.get("run_id"))),
        409, "只能重新提交此报告中已明确失败的发布");
    Problem.require(rows.pendingForOwner(a.id()) == 0, 409, "上一笔发布仍在确认，请稍后再试");
    for (String f :
        List.of("artifact_hash", "spdx_hash", "cdx_hash", "report_hash", "manifest_hash"))
      artifacts.read(run.get(f).toString());
    String sw = Digests.sha256(version.get("software_id").toString()),
        ver = Digests.sha256(version.get("label").toString()),
        proof = Digests.sha256(runId);
    var liveIdentity=chain.call("SoftwareIdentityRegistry","current",List.of("h:"+sw));
    Problem.require(Boolean.parseBoolean(liveIdentity.get(2).toString())
        && liveIdentity.get(3).toString().equals(identity.get("revision").toString()),409,
        "身份权威账本与发布镜像尚未同步，请等待确认");
    String nonce =
        chain
            .call("SoftwareReleaseRegistry", "nonces", List.of("a:" + a.address()))
            .get(0)
            .toString();
    long chainTimestamp =
        Long.parseLong(
            chain.call("SoftwareIdentityRegistry", "clockNow", List.of()).get(0).toString());
    // A read can see an old block. Use its timestamp only to identify the chain's time unit.
    String deadline = signingDeadline(chainTimestamp, Instant.now());
    String digest =
        IdentityService.hex(
            chain
                .call(
                    "SoftwareReleaseRegistry",
                    "intent",
                    List.of("h:" + sw, "h:" + ver, "h:" + proof, "i:" + nonce, "i:" + deadline))
                .get(0));
    String signature = keys.sign(identity.get("key_id").toString(), digest),
        key =
            IdentityService.hex(
                chain
                    .call("SoftwareReleaseRegistry", "keyOf", List.of("h:" + sw, "h:" + ver))
                    .get(0));
    String id = previous == null ? UUID.randomUUID().toString() : previous.get("id").toString();
    String op = UUID.randomUUID().toString();
    Map<String, Object> manifest = new LinkedHashMap<>();
    manifest.put("software", sw);
    manifest.put("version", ver);
    manifest.put("evidence", proof);
    manifest.put("nonce", nonce);
    manifest.put("deadline", deadline);
    manifest.put("digest", digest);
    manifest.put("network", chain.network());
    manifest.put("group", "group0");
    manifest.put("contract", chain.address("SoftwareReleaseRegistry"));
    manifest.put("artifact", version.get("artifact_hash"));
    manifest.put("inputKind", version.get("input_kind"));
    manifest.put("keyRevision", identity.get("key_revision"));
    manifest.put("identityRevision", identity.get("revision"));
    manifest.put("did", identity.get("did"));
    manifest.put("assertionMethod", identity.get("did") + "#key-" + identity.get("key_revision"));
    Map<String, Object> record = new HashMap<>();
    record.put("id", id);
    record.put("version", version.get("id"));
    record.put("run", runId);
    record.put("releaseKey", key);
    record.put("signature", signature);
    record.put("manifest", Json.write(manifest));
    record.put("keyRevision", identity.get("key_revision"));
    record.put("identityRevision", identity.get("revision"));
    record.put("operation", op);
    if (previous == null) rows.insert(record);
    else Problem.require(rows.retryFailed(record) == 1, 409, "发布状态已变化，请刷新后查看");
    commands.enqueue(
        op,
        "RELEASE_PUBLISH",
        id,
        a.id(),
        "SoftwareReleaseRegistry",
        "publish",
        List.of(
            "h:" + sw, "h:" + ver, "h:" + proof, "i:" + nonce, "i:" + deadline, "b:" + signature),
        Map.of());
    audit.add(a.id(), "PUBLISH", id, "PENDING", op);
    return rows.get(id);
  }

  static String signingDeadline(long chainTimestamp, Instant now) {
    Instant expiresAt = now.plus(Duration.ofMinutes(10));
    return Long.toString(chainTimestamp >= 1_000_000_000_000L
        ? expiresAt.toEpochMilli() : expiresAt.getEpochSecond());
  }

  @Transactional
  public Object revoke(Actor a, String id, String reason) {
    a.requireRole("ADMIN", "PUBLISHER");
    a.requireReady();
    var r = access(a, id);
    a.requireOwner(r);
    Problem.require(
        "ACTIVE".equals(r.get("state")) && r.get("pending_operation") == null,
        409,
        "仅已发布且没有待确认操作的记录可撤销");
    Problem.require(reason != null && !reason.isBlank() && reason.length() <= 500, 400, "请填写撤销原因");
    String op =
        commands.enqueue(
            "RELEASE_REVOKE",
            id,
            a.id(),
            "SoftwareReleaseRegistry",
            "revoke",
            List.of("h:" + r.get("release_key"), "h:" + Digests.sha256(reason)),
            Map.of("reason", reason));
    rows.pending(id, op, reason);
    return Map.of("operation", op, "state", "PENDING");
  }

  public Map<String, Object> access(Actor a, String id) {
    var r = rows.get(id);
    Problem.require(
        r != null && ((Number) r.get("org")).longValue() == a.org(), 404, "发布记录不存在或无访问权限");
    return r;
  }

  public Object list(Actor a) {
    return rows.list(a.org());
  }

  public boolean supports(String kind) {
    return kind.startsWith("RELEASE_");
  }

  public void confirmed(String kind, String id, Map<String, Object> p) {
    rows.state(id, kind.equals("RELEASE_PUBLISH") ? "ACTIVE" : "REVOKED");
    audit.add(null, kind, id, "CONFIRMED", "");
  }

  public void failed(String kind, String id, String reason) {
    rows.state(id, kind.equals("RELEASE_PUBLISH") ? "FAILED" : "ACTIVE");
  }
}

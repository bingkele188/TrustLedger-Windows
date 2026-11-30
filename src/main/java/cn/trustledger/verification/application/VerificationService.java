package cn.trustledger.verification.application;

import cn.trustledger.iam.domain.Actor;
import cn.trustledger.identity.application.IdentityService;
import cn.trustledger.identity.port.IdentityRepository;
import cn.trustledger.platform.application.Json;
import cn.trustledger.platform.domain.*;
import cn.trustledger.platform.port.*;
import cn.trustledger.publication.application.PublicationService;
import cn.trustledger.scan.application.ScanService;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.zip.*;
import org.springframework.stereotype.Service;

@Service
public class VerificationService {
  private final PublicationService publications;
  private final ScanService scans;
  private final IdentityRepository identities;
  private final Blockchain chain;
  private final Artifacts artifacts;
  private final KeyVault keys;

  public VerificationService(
      PublicationService p,
      ScanService s,
      IdentityRepository i,
      Blockchain c,
      Artifacts a,
      KeyVault k) {
    publications = p;
    scans = s;
    identities = i;
    chain = c;
    artifacts = a;
    keys = k;
  }

  public Map<String, Object> verify(Actor actor, String id, byte[] uploaded) {
    var publication = publications.access(actor, id);
    var run = scans.access(actor, publication.get("run_id").toString());
    var manifest = Json.map(publication.get("manifest").toString());
    Map<String, String> checks = new LinkedHashMap<>();
    checks.put(
        "artifact",
        uploaded == null
            ? "NOT_PROVIDED"
            : Digests.sha256(uploaded).equals(publication.get("artifact_hash")) ? "PASS" : "FAIL");
    boolean files = true;
    for (String f :
        List.of("artifact_hash", "spdx_hash", "cdx_hash", "report_hash", "manifest_hash"))
      files &= run.get(f) != null && artifacts.valid(run.get(f).toString());
    checks.put("evidenceFiles", files ? "PASS" : "FAIL");
    long revision = ((Number) publication.get("identity_revision")).longValue();
    var history =
        identities.history(publication.get("software_id").toString()).stream()
            .filter(
                r ->
                    ((Number) r.get("revision")).longValue() == revision
                        && "CONFIRMED".equals(r.get("state")))
            .findFirst();
    Map<String, Object> keyRecord = history.orElse(null);
    String pub = "";
    boolean sig = false;
    try {
      if (keyRecord != null) {
        var document =
            Json.tree(
                new String(
                    artifacts.read(keyRecord.get("document_hash").toString()),
                    StandardCharsets.UTF_8));
        pub = DidKeys.rawHex(document.path("verificationMethod").get(0));
        sig =
            keys.verify(
                pub, manifest.get("digest").toString(), publication.get("signature").toString());
      }
    } catch (Exception ignored) {
    }
    checks.put("signature", sig ? "PASS" : "FAIL");
    boolean revoked = false, active = false;
    try {
      var anchor =
          chain.call(
              "SoftwareReleaseRegistry",
              "releases",
              List.of("h:" + publication.get("release_key")));
      String sw = Digests.sha256(publication.get("software_id").toString());
      var current = chain.call("SoftwareIdentityRegistry", "current", List.of("h:" + sw));
      var evidence =
          chain.call(
              "ScanEvidenceRegistry",
              "binding",
              List.of("h:" + Digests.sha256(run.get("id").toString())));
      var historicalDoc =
          chain.call("SoftwareIdentityRegistry", "documents", List.of("h:" + sw, "i:" + revision));
      var historicalKey =
          chain.call(
              "SoftwareIdentityRegistry",
              "keys",
              List.of("h:" + sw, "i:" + publication.get("key_revision")));
      String digest =
          IdentityService.hex(
              chain
                  .call(
                      "SoftwareReleaseRegistry",
                      "intent",
                      List.of(
                          "h:" + manifest.get("software"),
                          "h:" + manifest.get("version"),
                          "h:" + manifest.get("evidence"),
                          "i:" + manifest.get("nonce"),
                          "i:" + manifest.get("deadline")))
                  .get(0));
      boolean binding =
          IdentityService.hex(anchor.get(0)).equals(sw)
              && IdentityService.hex(anchor.get(1)).equals(Digests.sha256(run.get("id").toString()))
              && IdentityService.hex(anchor.get(2)).equals(publication.get("artifact_hash"))
              && IdentityService.hex(anchor.get(4)).equals(manifest.get("digest"))
              && digest.equals(manifest.get("digest"))
              && manifest.get("network").equals(chain.network())
              && manifest
                  .get("contract")
                  .toString()
                  .equalsIgnoreCase(chain.address("SoftwareReleaseRegistry"))
              && anchor.get(6).toString().equals(publication.get("key_revision").toString())
              && anchor.get(7).toString().equals(Long.toString(revision));
      checks.put("releaseAnchor", binding ? "PASS" : "FAIL");
      checks.put(
          "reviewedEvidence",
          IdentityService.hex(evidence.get(3)).equals(run.get("manifest_hash"))
                  && IdentityService.hex(evidence.get(4)).equals(run.get("report_hash"))
                  && evidence.get(6).toString().equals("2")
              ? "PASS"
              : "FAIL");
      checks.put(
          "historicalIdentity",
          keyRecord != null
                  && IdentityService.hex(historicalDoc.get(0))
                      .equals(keyRecord.get("document_hash"))
                  && historicalKey
                      .get(0)
                      .toString()
                      .equalsIgnoreCase(keyRecord.get("address").toString())
                  && anchor.get(3).toString().equalsIgnoreCase(historicalKey.get(0).toString())
                  && pub.equals(keyRecord.get("public_hex"))
              ? "PASS"
              : "FAIL");
      revoked = Boolean.parseBoolean(anchor.get(5).toString());
      active = Boolean.parseBoolean(current.get(2).toString());
      checks.put("currentIdentity", active ? "ACTIVE" : "DEACTIVATED");
      checks.put("revocation", revoked ? "REVOKED" : "ACTIVE");
    } catch (Exception e) {
      checks.put("releaseAnchor", "UNKNOWN");
      checks.put("reviewedEvidence", "UNKNOWN");
      checks.put("historicalIdentity", "UNKNOWN");
      checks.put("currentIdentity", "UNKNOWN");
      checks.put("revocation", "UNKNOWN");
    }
    String result =
        checks.containsValue("FAIL")
            ? "INVALID"
            : checks.containsValue("UNKNOWN")
                ? "UNKNOWN"
                : revoked
                    ? "REVOKED"
                    : !active
                        ? "IDENTITY_DEACTIVATED"
                        : uploaded == null ? "RECORD_VERIFIED" : "VERIFIED";
    return Map.of(
        "result",
        result,
        "checks",
        checks,
        "checkedAt",
        java.time.Instant.now().toString(),
        "publication",
        id,
        "inputKind",
        publication.get("input_kind"),
        "meaning",
        "核验文件、签名、审核证据和链上状态的一致性；不等于软件无漏洞。");
  }

  public byte[] export(Actor a, String id) throws Exception {
    var p = publications.access(a, id);
    String run = p.get("run_id").toString();
    ByteArrayOutputStream bytes = new ByteArrayOutputStream();
    try (ZipOutputStream z = new ZipOutputStream(bytes)) {
      for (String type : List.of("spdx", "cyclonedx", "report", "manifest")) {
        z.putNextEntry(new ZipEntry(type + ".json"));
        z.write(scans.file(a, run, type));
        z.closeEntry();
      }
      z.putNextEntry(new ZipEntry("publication.json"));
      z.write(Json.write(p).getBytes(StandardCharsets.UTF_8));
      z.closeEntry();
      z.putNextEntry(new ZipEntry("verification.json"));
      z.write(Json.write(verify(a, id, null)).getBytes(StandardCharsets.UTF_8));
      z.closeEntry();
    }
    return bytes.toByteArray();
  }
}

package cn.trustledger.identity.application;

import cn.trustledger.iam.domain.Actor;
import cn.trustledger.iam.port.IamRepository;
import cn.trustledger.identity.port.IdentityRepository;
import cn.trustledger.platform.application.Json;
import cn.trustledger.platform.domain.*;
import cn.trustledger.platform.port.*;
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class IdentityService implements ChainProjection {
  public static final String CONTRACT = "SoftwareIdentityRegistry";
  private final IdentityRepository rows;
  private final IamRepository iam;
  private final KeyVault keys;
  private final Artifacts artifacts;
  private final ChainCommands commands;
  private final Blockchain chain;
  private final AuditLog audit;

  public IdentityService(
      IdentityRepository r,
      IamRepository i,
      KeyVault k,
      Artifacts a,
      ChainCommands c,
      Blockchain b,
      AuditLog log) {
    rows = r;
    iam = i;
    keys = k;
    artifacts = a;
    commands = c;
    chain = b;
    audit = log;
  }

  private String did(String id) {
    return "did:trustledger:" + chain.identityNetwork() + ":identity:" + id;
  }

  @Transactional
  public String ensureOrganization(Actor actor) {
    var org = iam.organizationById(actor.org());
    Object id = org.get("did_id");
    if (id != null) return rows.get(id.toString()).get("did").toString();
    String next = UUID.randomUUID().toString();
    create(actor, next, "ORGANIZATION", org.get("name").toString(), "", did(next));
    iam.organizationDid(actor.org(), next);
    return did(next);
  }

  @Transactional
  public Map<String, Object> createSoftware(
      Actor actor, String id, String name, String description) {
    actor.requireRole("ADMIN", "PUBLISHER");
    actor.requireReady();
    String controller = ensureOrganization(actor);
    return create(actor, id, "SOFTWARE", name, description, controller);
  }

  private Map<String, Object> create(
      Actor actor, String id, String kind, String name, String description, String controller) {
    KeyVault.Key key = keys.create();
    Map<String, Object> doc = document(did(id), controller, key, 1, name, description);
    String hash =
        artifacts.put(Json.write(doc).getBytes(StandardCharsets.UTF_8), "application/did+json");
    rows.insert(
        Map.of("id", id, "did", did(id), "kind", kind, "org", actor.org(), "owner", actor.id()));
    queue(
        actor,
        id,
        "IDENTITY_CREATE",
        "create",
        List.of("h:" + Digests.sha256(id), "h:" + hash, "a:" + key.address()),
        1,
        1,
        key.id(),
        hash,
        "ACTIVE");
    return rows.get(id);
  }

  private Map<String, Object> document(
      String did,
      String controller,
      KeyVault.Key key,
      long keyRevision,
      String name,
      String description) {
    String method = did + "#key-" + keyRevision;
    Map<String, Object> doc = new LinkedHashMap<>();
    doc.put(
        "@context",
        List.of(
            "https://www.w3.org/ns/did/v1", "https://w3id.org/security/suites/jws-2020/v1",
            Map.of("name", "https://schema.org/name", "description", "https://schema.org/description")));
    doc.put("id", did);
    doc.put("controller", controller);
    doc.put(
        "verificationMethod",
        List.of(
            Map.of(
                "id",
                method,
                "type",
                "JsonWebKey2020",
                "controller",
                did,
                "publicKeyJwk",
                DidKeys.jwk(key.publicHex()))));
    doc.put("authentication", List.of(method));
    doc.put("assertionMethod", List.of(method));
    doc.put("name", name);
    doc.put("description", description);
    return doc;
  }

  public Map<String, Object> access(Actor actor, String id, boolean owner) {
    var r = rows.get(id);
    Problem.require(
        r != null && ((Number) r.get("org")).longValue() == actor.org(), 404, "身份不存在或无访问权限");
    if (owner) actor.requireOwner(r);
    return r;
  }

  public List<Map<String, Object>> list(Actor a) {
    return rows.list(a.org());
  }

  public List<Map<String, Object>> history(Actor a, String id) {
    access(a, id, false);
    return rows.history(id);
  }

  public Map<String, Object> get(Actor a, String id) {
    var r = access(a, id, false);
    Map<String, Object> result = new LinkedHashMap<>(r);
    if (r.get("document_hash") != null)
      result.put(
          "document",
          Json.tree(
              new String(
                  artifacts.read(r.get("document_hash").toString()), StandardCharsets.UTF_8)));
    result.put("history", rows.history(id));
    try { result.put("ledgerEvidence", chain.identityEvidence(id)); }
    catch(Exception e) { result.put("ledgerEvidence", Map.of("state","UNKNOWN")); }
    return result;
  }

  @Transactional
  public Map<String, Object> update(
      Actor actor,
      String id,
      long expected,
      String description,
      boolean rotate,
      boolean deactivate) {
    actor.requireRole("ADMIN", "PUBLISHER");
    actor.requireReady();
    var row = rows.lock(id);
    actor.requireOwner(row);
    Problem.require(
        "ACTIVE".equals(row.get("state")) && row.get("pending_operation") == null,
        409,
        "身份未激活或已有操作待确认");
    long revision = ((Number) row.get("revision")).longValue(),
        keyRevision = ((Number) row.get("key_revision")).longValue();
    Problem.require(expected == revision, 409, "身份版本已变化，请刷新后重试");
    Problem.require(description != null && description.length() <= 500, 400, "说明最多500字");
    String keyId = row.get("key_id").toString(), hash = row.get("document_hash").toString();
    List<String> args = new ArrayList<>(List.of("h:" + Digests.sha256(id), "i:" + revision));
    String kind, method;
    if (deactivate) {
      kind = "IDENTITY_DEACTIVATE";
      method = "deactivate";
    } else {
      Map<String, Object> old = Json.map(new String(artifacts.read(hash), StandardCharsets.UTF_8));
      KeyVault.Key key = rotate ? keys.create() : keys.describe(keyId);
      if (rotate) keyRevision++;
      Map<String, Object> doc =
          document(
              row.get("did").toString(),
              old.get("controller").toString(),
              key,
              keyRevision,
              old.get("name").toString(),
              description);
      hash =
          artifacts.put(Json.write(doc).getBytes(StandardCharsets.UTF_8), "application/did+json");
      if (rotate) {
        BigInteger clock =
            new BigInteger(chain.call(CONTRACT, "clockNow", List.of()).get(0).toString());
        String deadline =
            clock
                .add(
                    BigInteger.valueOf(
                        clock.compareTo(BigInteger.valueOf(1_000_000_000_000L)) > 0 ? 600000 : 600))
                .toString();
        String digest =
            hex(
                chain
                    .call(
                        CONTRACT,
                        "rotationIntent",
                        List.of(
                            "h:" + Digests.sha256(id),
                            "i:" + revision,
                            "a:" + key.address(),
                            "h:" + hash,
                            "i:" + deadline))
                    .get(0));
        args.addAll(
            List.of(
                "a:" + key.address(),
                "h:" + hash,
                "i:" + deadline,
                "b:" + keys.sign(keyId, digest),
                "b:" + keys.sign(key.id(), digest)));
        keyId = key.id();
        kind = "IDENTITY_ROTATE";
        method = "rotate";
      } else {
        args.add("h:" + hash);
        kind = "IDENTITY_UPDATE";
        method = "update";
      }
    }
    String op =
        queue(
            actor,
            id,
            kind,
            method,
            args,
            revision + 1,
            keyRevision,
            keyId,
            hash,
            deactivate ? "DEACTIVATED" : "ACTIVE");
    return Map.of("operation", op, "state", "PENDING");
  }

  private String queue(
      Actor a,
      String id,
      String kind,
      String method,
      List<String> args,
      long revision,
      long keyRevision,
      String keyId,
      String hash,
      String state) {
    String op = UUID.randomUUID().toString();
    Map<String, Object> p = new LinkedHashMap<>();
    p.put("id", id);
    p.put("revision", revision);
    p.put("keyRevision", keyRevision);
    p.put("keyId", keyId);
    p.put("documentHash", hash);
    p.put("state", state);
    p.put("operation", op);
    rows.pending(id, op);
    rows.revision(p);
    commands.enqueue(op, kind, id, a.id(), CONTRACT, method, args, p);
    audit.add(a.id(), kind, id, "PENDING", op);
    return op;
  }

  public static String hex(Object x) {
    return x instanceof byte[] b
        ? HexFormat.of().formatHex(b)
        : x.toString().replaceFirst("^0x", "");
  }

  public Map<String, Object> resolve(Actor a, String did) {
    return resolve(a, did, null);
  }

  public Map<String, Object> resolve(Actor a, String did, String versionId) {
    // DID Core 3.1: resolve accepts a DID, not a DID URL or a URL to fetch.
    String idchar = "(?:[A-Za-z0-9._-]|%[0-9A-Fa-f]{2})";
    if (did == null || did.length() > 4096
        || !did.matches("did:[a-z0-9]+:(?:" + idchar + "|:)*" + idchar))
      return resolutionError("invalidDid", null);
    if (!did.startsWith("did:trustledger:"))
      return resolutionError("methodNotSupported", null);
    if (!did.matches("did:trustledger:[0-9a-f]{64}:(?:group0|identity):[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}"))
      return resolutionError("invalidDid", null);
    if (versionId != null && !versionId.matches("[1-9][0-9]{0,17}"))
      return resolutionError("invalidOptions", null);
    var row = rows.byDid(did);
    // Hide the existence of another organization's identity using the same result as absence.
    if (row == null || ((Number) row.get("org")).longValue() != a.org()
        || row.get("document_hash") == null)
      return resolutionError("notFound", null);
    try {
      var onchain =
          chain.call(CONTRACT, "current", List.of("h:" + Digests.sha256(row.get("id").toString())));
      boolean same =
          hex(onchain.get(4)).equals(row.get("document_hash"))
              && onchain.get(3).toString().equals(row.get("revision").toString())
              && Boolean.parseBoolean(onchain.get(2).toString())
                  == "ACTIVE".equals(row.get("state"));
      if (!same) return resolutionError("internalError", "MISMATCH");
    } catch (Exception e) {
      return resolutionError("internalError", "UNKNOWN");
    }
    try {
      Map<String,Object> selected = row;
      if (versionId != null && !versionId.equals(row.get("revision").toString())) {
        selected = rows.history(row.get("id").toString()).stream()
            .filter(r -> versionId.equals(r.get("revision").toString()) && "CONFIRMED".equals(r.get("state")))
            .findFirst().orElse(null);
        if(selected == null) return resolutionError("notFound", null);
        var anchor = chain.call(CONTRACT, "documents", List.of("h:" + Digests.sha256(row.get("id").toString()), "i:" + versionId));
        if(!hex(anchor.get(0)).equals(selected.get("document_hash")))return resolutionError("internalError", "MISMATCH");
      }
      String hash = selected.get("document_hash").toString();
      byte[] raw = artifacts.read(hash);
      var document = Json.tree(new String(raw, StandardCharsets.UTF_8));
      if (!Digests.sha256(raw).equals(hash) || !did.equals(document.path("id").asText()))
        return resolutionError("internalError", "MISMATCH");
      Map<String, Object> metadata = new LinkedHashMap<>();
      metadata.put("versionId", selected.get("revision").toString());
      metadata.put("deactivated", "DEACTIVATED".equals(row.get("state")));
      metadata.put("chainVerification", "MATCH");
      metadata.put("sourceDocumentHash", hash);
      metadata.put("ledger",chain.identityEvidence(row.get("id").toString()));
      // This endpoint returns the abstract data model (resolve), not resolveRepresentation.
      // DID Core 7.1.2 forbids contentType in this success metadata.
      // @context belongs to a JSON-LD representation, not the abstract DID data model.
      var model = ((com.fasterxml.jackson.databind.node.ObjectNode) document).deepCopy();
      model.remove("@context");
      boolean normalized = false;
      // A DID method may derive its document from authenticated ledger data. Normalize the
      // old raw X||Y key to an equivalent JWK only after checking the anchored source bytes.
      // The immutable source artifact and its historical hash are never rewritten.
      for(var verification : model.path("verificationMethod")) {
        if(verification.path("type").asText().equals("EcdsaSecp256k1VerificationKey2019") && verification.has("publicKeyHex")) {
          var target=(com.fasterxml.jackson.databind.node.ObjectNode)verification;
          var jwk=DidKeys.jwk(DidKeys.rawHex(target));
          target.remove("publicKeyHex");target.put("type","JsonWebKey2020");
          target.set("publicKeyJwk",Json.M.valueToTree(jwk));normalized=true;
        }
      }
      if(normalized)metadata.put("legacyKeyRepresentationNormalized",true);
      return Map.of("didResolutionMetadata", Map.of(), "didDocument", model,
          "didDocumentMetadata", metadata);
    } catch (Exception e) {
      return resolutionError("internalError", "MISMATCH");
    }
  }

  public Map<String,Object> resolveRepresentation(Actor actor,String did,String versionId,String accept) {
    if(!"application/did+json".equals(accept))return Map.of("didResolutionMetadata",Map.of("error","representationNotSupported"),
        "didDocumentStream","","didDocumentMetadata",Map.of());
    var result=resolve(actor,did,versionId);
    if(result.get("didDocument")==null)return Map.of("didResolutionMetadata",result.get("didResolutionMetadata"),
        "didDocumentStream","","didDocumentMetadata",Map.of());
    return Map.of("didResolutionMetadata",Map.of("contentType","application/did+json"),
        "didDocumentStream",Json.write(result.get("didDocument")),"didDocumentMetadata",result.get("didDocumentMetadata"));
  }

  /** A short-lived, purpose-bound proof of control for external DID/JWS verifiers. */
  @Transactional
  public Map<String,Object> proof(Actor actor, String id, String audience, String nonce) {
    actor.requireRole("ADMIN", "PUBLISHER"); actor.requireReady();
    var row = access(actor,id,true);
    Problem.require("ACTIVE".equals(row.get("state")) && row.get("pending_operation")==null,409,"身份尚未生效或正在变更");
    Problem.require(audience!=null&&audience.length()<=256&&(audience.startsWith("https://")||audience.startsWith("urn:")),400,"需要HTTPS或URN验证方标识");
    Problem.require(nonce!=null&&nonce.matches("[A-Za-z0-9_-]{16,128}"),400,"挑战码需要16至128个URL安全字符");
    var resolution=resolve(actor,row.get("did").toString());
    Problem.require(resolution.get("didDocument")!=null,409,"身份账本尚未确认");
    String did=row.get("did").toString(), kid=did+"#key-"+row.get("key_revision");
    long issued=java.time.Instant.now().getEpochSecond(),expires=issued+300;
    var b64=Base64.getUrlEncoder().withoutPadding();
    String header=b64.encodeToString(Json.write(Map.of("alg","ES256K","typ","JWT","kid",kid)).getBytes(StandardCharsets.UTF_8));
    String payload=b64.encodeToString(Json.write(Map.of("iss",did,"sub",did,"aud",audience,"nonce",nonce,
        "iat",issued,"exp",expires,"purpose","urn:trustledger:did-control-proof")).getBytes(StandardCharsets.UTF_8));
    String input=header+"."+payload;
    byte[] signed=Digests.bytes(keys.sign(row.get("key_id").toString(),Digests.sha256(input)));
    Problem.require(signed.length==65,500,"签名编码无效");
    audit.add(actor.id(),"DID_CONTROL_PROOF",id,"SIGNED",kid);
    return Map.of("jwt",input+"."+b64.encodeToString(Arrays.copyOf(signed,64)),"expiresAt",expires,"did",did,"verificationMethod",kid);
  }

  private Map<String, Object> resolutionError(String error, String chainVerification) {
    Map<String, Object> metadata = new LinkedHashMap<>();
    metadata.put("error", error);
    if (chainVerification != null) metadata.put("chainVerification", chainVerification);
    Map<String, Object> result = new LinkedHashMap<>();
    result.put("didResolutionMetadata", metadata);
    result.put("didDocument", null);
    result.put("didDocumentMetadata", Map.of());
    return result;
  }

  public boolean supports(String kind) {
    return kind.startsWith("IDENTITY_");
  }

  public void confirmed(String kind, String entity, Map<String, Object> p) {
    rows.apply(p);
    rows.revisionState(entity, ((Number) p.get("revision")).longValue(), "CONFIRMED");
    audit.add(null, kind, entity, "CONFIRMED", Json.str(p, "operation"));
  }

  public void failed(String kind, String id, String reason) {
    var r = rows.get(id);
    if (r != null) {
      rows.revisionState(id, ((Number) r.get("revision")).longValue() + 1, "FAILED");
      rows.failed(id);
    }
  }
}

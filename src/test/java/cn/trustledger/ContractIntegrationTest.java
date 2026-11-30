package cn.trustledger;

import static org.junit.jupiter.api.Assertions.*;

import cn.trustledger.identity.application.IdentityService;
import cn.trustledger.platform.application.Json;
import cn.trustledger.platform.domain.Digests;
import java.math.BigInteger;
import java.nio.file.*;
import java.util.*;
import org.fisco.bcos.sdk.v3.*;
import org.fisco.bcos.sdk.v3.client.*;
import org.fisco.bcos.sdk.v3.crypto.*;
import org.fisco.bcos.sdk.v3.crypto.keypair.*;
import org.fisco.bcos.sdk.v3.crypto.signature.*;
import org.fisco.bcos.sdk.v3.model.*;
import org.fisco.bcos.sdk.v3.transaction.manager.*;
import org.junit.jupiter.api.*;

/**
 * Uses newly deployed, isolated contracts on the local five-node network; never edits application
 * contracts.
 */
@Tag("chain")
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class ContractIntegrationTest {
  static final String ORG = "OrganizationRegistry",
      DID = "SoftwareIdentityRegistry",
      SCAN = "ScanEvidenceRegistry",
      RELEASE = "SoftwareReleaseRegistry";
  BcosSDK sdk;
  Client client;
  CryptoSuite crypto = new CryptoSuite(0);
  CryptoKeyPair root, owner, reviewer, outsider, assertion, next;
  Map<String, String> addresses = new LinkedHashMap<>(), abis = new HashMap<>();
  byte[] software, version, proof, artifact, document, snapshot;
  BigInteger deadline;
  int scenarios;

  @BeforeAll
  void boot() throws Exception {
    Path runtime =
        Path.of(System.getProperty("trustledger.root", ".")).toAbsolutePath().resolve("runtime");
    sdk = BcosSDK.build(runtime.resolve("sdk.toml").toString());
    client = sdk.getClient("group0");
    root = crypto.generateRandomKeyPair();
    for (String n : List.of(ORG, DID, SCAN, RELEASE)) abis.put(n, resource(n + ".abi"));
    addresses.put(ORG, deploy(ORG, List.of()));
    byte[] network =
        Digests.bytes(client.getBlockHashByNumber(BigInteger.ZERO).getBlockHashByNumber());
    addresses.put(DID, deploy(DID, List.of(addresses.get(ORG), network)));
    addresses.put(SCAN, deploy(SCAN, List.of(addresses.get(ORG), addresses.get(DID))));
    addresses.put(
        RELEASE, deploy(RELEASE, List.of(addresses.get(DID), addresses.get(SCAN), network)));
    Files.createDirectories(Path.of("docs/evidence"));
    Files.writeString(
        Path.of("docs/evidence/contract-test-deployment.json"),
        Json.write(
            Map.of(
                "network",
                HexFormat.of().formatHex(network),
                "contracts",
                addresses,
                "sealers",
                client.getSealerList().getSealerList().size())));
    assertEquals(5, client.getSealerList().getSealerList().size());
  }

  String resource(String n) throws Exception {
    try (var in = getClass().getResourceAsStream("/contracts/" + n)) {
      return new String(in.readAllBytes(), java.nio.charset.StandardCharsets.UTF_8);
    }
  }

  AssembleTransactionProcessor processor(CryptoKeyPair k) {
    return new AssembleTransactionProcessor(
        client,
        k,
        client.getGroup(),
        client.getChainId(),
        (org.fisco.bcos.sdk.v3.transaction.tools.ContractLoader) null);
  }

  String deploy(String name, List<Object> args) throws Exception {
    var r =
        processor(root)
            .deployAndGetResponse(abis.get(name), resource(name + ".bin"), args)
            .getTransactionReceipt();
    assertNotNull(r);
    assertTrue(r.isStatusOK());
    return r.getContractAddress();
  }

  byte[] hash(String s) {
    return Digests.bytes(Digests.sha256(s));
  }

  byte[] op() {
    return hash(UUID.randomUUID().toString());
  }

  BigInteger n(long x) {
    return BigInteger.valueOf(x);
  }

  String hex(Object x) {
    return IdentityService.hex(x);
  }

  List<Object> call(String c, String method, Object... args) throws Exception {
    var r =
        processor(root)
            .sendCall(
                root.getAddress(), addresses.get(c), abis.get(c), method, Arrays.asList(args));
    assertEquals(0, r.getReturnCode());
    return r.getReturnObject();
  }

  TransactionReceipt tx(String c, String method, CryptoKeyPair k, Object... args) throws Exception {
    var r =
        processor(k)
            .sendTransactionAndGetResponse(
                addresses.get(c), abis.get(c), method, Arrays.asList(args))
            .getTransactionReceipt();
    assertNotNull(r, "Network errors must never count as contract rejection");
    return r;
  }

  void ok(String c, String m, CryptoKeyPair k, Object... a) throws Exception {
    assertTrue(tx(c, m, k, a).isStatusOK(), m);
  }

  void reject(String c, String m, CryptoKeyPair k, Object... a) throws Exception {
    assertFalse(tx(c, m, k, a).isStatusOK(), m);
  }

  @BeforeEach
  void fixture() throws Exception {
    scenarios++;
    owner = crypto.generateRandomKeyPair();
    reviewer = crypto.generateRandomKeyPair();
    outsider = crypto.generateRandomKeyPair();
    assertion = crypto.generateRandomKeyPair();
    next = crypto.generateRandomKeyPair();
    software = op();
    version = hash("1.0.0");
    proof = op();
    artifact = hash("original bytes");
    document = hash("document v1");
    snapshot = hash("snapshot");
    ok(ORG, "setMember", root, op(), owner.getAddress(), n(1), n(2));
    ok(ORG, "setMember", root, op(), reviewer.getAddress(), n(1), n(3));
    ok(ORG, "setMember", root, op(), outsider.getAddress(), n(2), n(3));
    ok(DID, "create", owner, op(), software, document, assertion.getAddress());
    ok(
        SCAN,
        "record",
        owner,
        op(),
        proof,
        software,
        version,
        artifact,
        hash("SBOM manifest"),
        hash("report"),
        snapshot);
    BigInteger clock = new BigInteger(call(DID, "clockNow").get(0).toString());
    deadline = clock.add(n(clock.longValue() > 1000000000000L ? 600000 : 600));
  }

  byte[] sign(byte[] digest, CryptoKeyPair k) {
    var s = (ECDSASignatureResult) crypto.sign(digest, k);
    byte[] out = new byte[65];
    System.arraycopy(s.getR(), 0, out, 0, 32);
    System.arraycopy(s.getS(), 0, out, 32, 32);
    int v = Byte.toUnsignedInt(s.getV());
    out[64] = (byte) (v < 27 ? v + 27 : v);
    return out;
  }

  byte[] intent(BigInteger nonce, BigInteger until) throws Exception {
    return Digests.bytes(
        hex(call(RELEASE, "intent", software, version, proof, nonce, until).get(0)));
  }

  void approve() throws Exception {
    ok(SCAN, "review", reviewer, op(), proof, true);
  }

  void publish() throws Exception {
    ok(
        RELEASE,
        "publish",
        owner,
        op(),
        software,
        version,
        proof,
        n(0),
        deadline,
        sign(intent(n(0), deadline), assertion));
  }

  void rotate() throws Exception {
    byte[] doc = hash("document v2");
    byte[] digest =
        Digests.bytes(
            hex(
                call(DID, "rotationIntent", software, n(1), next.getAddress(), doc, deadline)
                    .get(0)));
    ok(
        DID,
        "rotate",
        owner,
        op(),
        software,
        n(1),
        next.getAddress(),
        doc,
        deadline,
        sign(digest, assertion),
        sign(digest, next));
  }

  @Test
  void nonAdministratorCannotAssignRoles() throws Exception {
    reject(ORG, "setMember", owner, op(), outsider.getAddress(), n(1), n(1));
  }

  @Test
  void foreignControllerCannotUpdateIdentity() throws Exception {
    reject(DID, "update", outsider, op(), software, n(1), hash("changed"));
  }

  @Test
  void staleDocumentRevisionRejected() throws Exception {
    reject(DID, "update", owner, op(), software, n(0), hash("changed"));
  }

  @Test
  void administratorStillCannotReviewOwnEvidence() throws Exception {
    ok(ORG, "setMember", root, op(), owner.getAddress(), n(1), n(1));
    reject(SCAN, "review", owner, op(), proof, true);
  }

  @Test
  void differentOrganizationCannotReview() throws Exception {
    reject(SCAN, "review", outsider, op(), proof, true);
  }

  @Test
  void unapprovedEvidenceCannotPublish() throws Exception {
    reject(
        RELEASE,
        "publish",
        owner,
        op(),
        software,
        version,
        proof,
        n(0),
        deadline,
        sign(intent(n(0), deadline), assertion));
  }

  @Test
  void alteredSignedMessageRejected() throws Exception {
    approve();
    reject(
        RELEASE,
        "publish",
        owner,
        op(),
        software,
        version,
        proof,
        n(0),
        deadline,
        sign(hash("changed message"), assertion));
  }

  @Test
  void expiredSignatureRejected() throws Exception {
    approve();
    reject(
        RELEASE,
        "publish",
        owner,
        op(),
        software,
        version,
        proof,
        n(0),
        n(1),
        sign(intent(n(0), n(1)), assertion));
  }

  @Test
  void transactionAccountCannotSubstituteAssertionKey() throws Exception {
    approve();
    reject(
        RELEASE,
        "publish",
        owner,
        op(),
        software,
        version,
        proof,
        n(0),
        deadline,
        sign(intent(n(0), deadline), owner));
  }

  @Test
  void signatureFromAnotherNetworkAndContractRejected() throws Exception {
    approve();
    String other =
        deploy(RELEASE, List.of(addresses.get(DID), addresses.get(SCAN), hash("other network")));
    var response =
        processor(root)
            .sendCall(
                root.getAddress(),
                other,
                abis.get(RELEASE),
                "intent",
                List.of(software, version, proof, n(0), deadline));
    byte[] digest = Digests.bytes(hex(response.getReturnObject().get(0)));
    reject(
        RELEASE,
        "publish",
        owner,
        op(),
        software,
        version,
        proof,
        n(0),
        deadline,
        sign(digest, assertion));
  }

  @Test
  void exactOperationRetryHasOneBusinessEffect() throws Exception {
    byte[] operation = op(), id = op();
    ok(DID, "create", owner, operation, id, document, assertion.getAddress());
    var second = tx(DID, "create", owner, operation, id, document, assertion.getAddress());
    assertTrue(second.isStatusOK());
    assertEquals("1", call(DID, "current", id).get(3).toString());
    assertTrue(second.getLogEntries() == null || second.getLogEntries().isEmpty());
  }

  @Test
  void operationReuseWithDifferentPayloadRejected() throws Exception {
    byte[] operation = op(), id = op();
    ok(DID, "create", owner, operation, id, document, assertion.getAddress());
    reject(DID, "create", owner, operation, id, hash("different"), assertion.getAddress());
  }

  @Test
  void operationReuseWithDifferentActorRejected() throws Exception {
    byte[] operation = op(), id = op();
    ok(DID, "create", owner, operation, id, document, assertion.getAddress());
    reject(DID, "create", outsider, operation, id, document, assertion.getAddress());
  }

  @Test
  void rotationRequiresBothKeyProofs() throws Exception {
    byte[] doc = hash("v2"),
        digest =
            Digests.bytes(
                hex(
                    call(DID, "rotationIntent", software, n(1), next.getAddress(), doc, deadline)
                        .get(0)));
    reject(
        DID,
        "rotate",
        owner,
        op(),
        software,
        n(1),
        next.getAddress(),
        doc,
        deadline,
        sign(digest, assertion),
        new byte[65]);
    assertEquals(
        assertion.getAddress().toLowerCase(),
        call(DID, "current", software).get(5).toString().toLowerCase());
  }

  @Test
  void keyRotationPreservesOldDocumentAndKey() throws Exception {
    rotate();
    assertEquals("2", call(DID, "current", software).get(3).toString());
    assertEquals("2", call(DID, "current", software).get(6).toString());
    assertEquals(hex(document), hex(call(DID, "documents", software, n(1)).get(0)));
    assertEquals(
        assertion.getAddress().toLowerCase(),
        call(DID, "keys", software, n(1)).get(0).toString().toLowerCase());
  }

  @Test
  void staleRotationCannotOverwriteNewKey() throws Exception {
    rotate();
    byte[] d = hash("third");
    byte[] digest =
        Digests.bytes(
            hex(
                call(DID, "rotationIntent", software, n(1), owner.getAddress(), d, deadline)
                    .get(0)));
    reject(
        DID,
        "rotate",
        owner,
        op(),
        software,
        n(1),
        owner.getAddress(),
        d,
        deadline,
        sign(digest, assertion),
        sign(digest, owner));
  }

  @Test
  void rotatedOutKeyCannotAuthorizeNewRelease() throws Exception {
    approve();
    rotate();
    reject(
        RELEASE,
        "publish",
        owner,
        op(),
        software,
        version,
        proof,
        n(0),
        deadline,
        sign(intent(n(0), deadline), assertion));
    ok(
        RELEASE,
        "publish",
        owner,
        op(),
        software,
        version,
        proof,
        n(0),
        deadline,
        sign(intent(n(0), deadline), next));
  }

  @Test
  void historicalReleaseKeepsSigningKeyRevisionAfterRotation() throws Exception {
    approve();
    publish();
    rotate();
    byte[] key = Digests.bytes(hex(call(RELEASE, "keyOf", software, version).get(0)));
    var r = call(RELEASE, "releases", key);
    assertEquals(assertion.getAddress().toLowerCase(), r.get(3).toString().toLowerCase());
    assertEquals("1", r.get(6).toString());
  }

  @Test
  void exactPublishOperationRetryDoesNotConsumeAnotherNonce() throws Exception {
    approve();
    byte[] operation = op(), signature = sign(intent(n(0), deadline), assertion);
    ok(RELEASE, "publish", owner, operation, software, version, proof, n(0), deadline, signature);
    ok(RELEASE, "publish", owner, operation, software, version, proof, n(0), deadline, signature);
    assertEquals("1", call(RELEASE, "nonces", owner.getAddress()).get(0).toString());
  }

  @Test
  void signatureReplayWithNewOperationRejected() throws Exception {
    approve();
    publish();
    reject(
        RELEASE,
        "publish",
        owner,
        op(),
        software,
        version,
        proof,
        n(0),
        deadline,
        sign(intent(n(0), deadline), assertion));
  }

  @Test
  void publishedVersionCannotBeOverwritten() throws Exception {
    approve();
    publish();
    reject(
        RELEASE,
        "publish",
        owner,
        op(),
        software,
        version,
        proof,
        n(1),
        deadline,
        sign(intent(n(1), deadline), assertion));
  }

  @Test
  void deactivatedIdentityCannotPublish() throws Exception {
    approve();
    ok(DID, "deactivate", owner, op(), software, n(1));
    reject(
        RELEASE,
        "publish",
        owner,
        op(),
        software,
        version,
        proof,
        n(0),
        deadline,
        sign(intent(n(0), deadline), assertion));
    assertFalse(Boolean.parseBoolean(call(DID, "current", software).get(2).toString()));
  }

  @Test
  void revocationRetainsOriginalEvidence() throws Exception {
    approve();
    publish();
    byte[] key = Digests.bytes(hex(call(RELEASE, "keyOf", software, version).get(0)));
    ok(RELEASE, "revoke", owner, op(), key, hash("security notice"));
    var r = call(RELEASE, "releases", key);
    assertTrue(Boolean.parseBoolean(r.get(5).toString()));
    assertEquals(hex(artifact), hex(r.get(2)));
    reject(RELEASE, "revoke", owner, op(), key, hash("again"));
  }

  @AfterAll
  void finish() throws Exception {
    if (sdk != null) sdk.stopAll();
  }

  @Test
  void storedStaticOperationPayloadMatchesLocalAbiEncoding() throws Exception {
    byte[] operation = op(), changed = op();
    ok(DID, "update", owner, operation, software, n(1), changed);
    String expected =
        cn.trustledger.platform.adapter.chain.OperationPayload.hash(
            abis.get(DID),
            "update",
            hex(operation),
            List.of("h:" + hex(software), "i:1", "h:" + hex(changed)));
    assertEquals(expected, hex(call(DID, "operations", operation).get(0)));
  }

  @Test
  void storedDynamicSignaturePayloadMatchesLocalAbiEncoding() throws Exception {
    approve();
    byte[] operation = op();
    byte[] sig = sign(intent(n(0), deadline), assertion);
    ok(RELEASE, "publish", owner, operation, software, version, proof, n(0), deadline, sig);
    var args =
        List.of(
            "h:" + hex(software),
            "h:" + hex(version),
            "h:" + hex(proof),
            "i:0",
            "i:" + deadline,
            "b:" + hex(sig));
    String expected =
        cn.trustledger.platform.adapter.chain.OperationPayload.hash(
            abis.get(RELEASE), "publish", hex(operation), args);
    assertEquals(expected, hex(call(RELEASE, "operations", operation).get(0)));
  }
}

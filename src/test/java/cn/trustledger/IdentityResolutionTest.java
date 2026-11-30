package cn.trustledger;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import cn.trustledger.iam.domain.Actor;
import cn.trustledger.iam.port.IamRepository;
import cn.trustledger.identity.application.IdentityService;
import cn.trustledger.identity.port.IdentityRepository;
import cn.trustledger.platform.application.Json;
import cn.trustledger.platform.domain.Digests;
import cn.trustledger.platform.port.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class IdentityResolutionTest {
  static final String ID = "12345678-1234-4321-abcd-123456789abc";
  static final String DID = "did:trustledger:" + "a".repeat(64) + ":group0:" + ID;
  final Actor actor = new Actor("user", "tester", "ADMIN", 1L, "key", true, "CONFIRMED", "0x123");
  IdentityRepository rows;
  Blockchain chain;
  Artifacts artifacts;
  IdentityService service;
  Map<String, Object> row;
  String hash;

  @BeforeEach void setup() {
    rows = mock(IdentityRepository.class);
    chain = mock(Blockchain.class);
    artifacts = mock(Artifacts.class);
    service = new IdentityService(rows, mock(IamRepository.class), mock(KeyVault.class),
        artifacts, mock(ChainCommands.class), chain, mock(AuditLog.class));
    byte[] document = Json.write(Map.of("id", DID, "controller", DID)).getBytes(StandardCharsets.UTF_8);
    hash = Digests.sha256(document);
    row = new HashMap<>(Map.of("id", ID, "did", DID, "org", 1L, "state", "ACTIVE",
        "revision", 7L, "document_hash", hash));
    when(rows.byDid(DID)).thenReturn(row);
    when(artifacts.read(hash)).thenReturn(document);
    when(chain.call(eq(IdentityService.CONTRACT), eq("current"), anyList()))
        .thenReturn(List.of("owner", 1L, true, 7L, hash, "key", 2L));
  }

  @Test void versionIsAsciiStringAndResolveDoesNotEmitRepresentationContentType() {
    var result = Json.tree(Json.write(service.resolve(actor, DID)));
    assertTrue(result.path("didDocumentMetadata").path("versionId").isTextual());
    assertEquals("7", result.path("didDocumentMetadata").path("versionId").asText());
    assertTrue(result.path("didDocumentMetadata").path("deactivated").isBoolean());
    assertFalse(result.path("didResolutionMetadata").has("contentType"));
    assertFalse(result.path("didResolutionMetadata").has("error"));
    assertEquals(DID, result.path("didDocument").path("id").asText());
  }

  @Test void representationProducesJsonStreamWithContentType() {
    var result=service.resolveRepresentation(actor,DID,null,"application/did+json");
    assertEquals(Map.of("contentType","application/did+json"),result.get("didResolutionMetadata"));
    assertEquals(DID,Json.tree(result.get("didDocumentStream").toString()).path("id").asText());
    assertFalse(result.containsKey("didDocument"));
  }

  @Test void legacyPublicKeyIsNormalizedOnlyAfterOriginalSourceHashChecks() {
    String rawKey="79be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798"+
        "483ada7726a3c4655da4fbfc0e1108a8fd17b448a68554199c47d08ffb10d4b8";
    byte[] source=Json.write(Map.of("id",DID,"verificationMethod",List.of(Map.of("id",DID+"#key-1",
        "type","EcdsaSecp256k1VerificationKey2019","controller",DID,"publicKeyHex",rawKey)))).getBytes(StandardCharsets.UTF_8);
    String anchored=Digests.sha256(source);row.put("document_hash",anchored);
    when(artifacts.read(anchored)).thenReturn(source);
    when(chain.call(eq(IdentityService.CONTRACT),eq("current"),anyList())).thenReturn(List.of("owner",1L,true,7L,anchored,"key",2L));
    var result=Json.tree(Json.write(service.resolve(actor,DID)));
    var vm=result.path("didDocument").path("verificationMethod").get(0);
    assertEquals("JsonWebKey2020",vm.path("type").asText());assertFalse(vm.has("publicKeyHex"));
    assertEquals(rawKey,cn.trustledger.platform.domain.DidKeys.rawHex(vm));
    assertTrue(result.path("didDocumentMetadata").path("legacyKeyRepresentationNormalized").asBoolean());
    assertEquals(anchored,result.path("didDocumentMetadata").path("sourceDocumentHash").asText());
    verify(artifacts,never()).put(any(),anyString());
  }

  @Test void failedRepresentationReturnsEmptyStream() {
    var result=service.resolveRepresentation(actor,DID,null,"application/did+cbor");
    assertEquals(Map.of("error","representationNotSupported"),result.get("didResolutionMetadata"));
    assertEquals("",result.get("didDocumentStream"));assertEquals(Map.of(),result.get("didDocumentMetadata"));
    verifyNoInteractions(rows,chain);
  }

  @ParameterizedTest
  @ValueSource(strings={"", "https://example.org/identity", "did:Trustledger:abc", "did:trustledger:",
      "did:trustledger:abc%ZZ", "did:trustledger:abc#key-1", "did:trustledger:abc?versionId=1",
      "did:trustledger:abc/part", "did:trustledger:abc ", "did:trustledger:abc"})
  void invalidDidProducesStandardErrorWithoutDatabaseOrNetwork(String did) {
    error(service.resolve(actor, did), "invalidDid");
    verifyNoInteractions(rows, chain);
  }

  @Test void unsupportedMethodProducesMethodError() {
    error(service.resolve(actor, "did:example:valid"), "methodNotSupported");
    verifyNoInteractions(rows, chain);
  }

  @Test void absentAndCrossOrganizationDidsAreIndistinguishable() {
    when(rows.byDid(DID)).thenReturn(null);
    var absent = service.resolve(actor, DID);
    row.put("org", 2L);
    when(rows.byDid(DID)).thenReturn(row);
    assertEquals(absent, service.resolve(actor, DID));
    error(absent, "notFound");
    verifyNoInteractions(chain);
  }

  @Test void pendingIdentityDoesNotExposeUnconfirmedDocument() {
    row.remove("document_hash");
    row.put("state", "PENDING");
    error(service.resolve(actor, DID), "notFound");
    verifyNoInteractions(chain, artifacts);
  }

  @Test void unreachableLedgerNeverReturnsSuccessfulCachedDocument() {
    when(chain.call(anyString(), anyString(), anyList())).thenThrow(new IllegalStateException("offline"));
    var result = service.resolve(actor, DID);
    error(result, "internalError");
    assertEquals("UNKNOWN", ((Map<?, ?>) result.get("didResolutionMetadata")).get("chainVerification"));
  }

  @Test void staleLocalRevisionIsAResolutionFailure() {
    row.put("revision", 6L);
    error(service.resolve(actor, DID), "internalError");
  }

  @Test void documentBytesMustMatchTheirAnchor() {
    when(artifacts.read(hash)).thenReturn("{}".getBytes(StandardCharsets.UTF_8));
    error(service.resolve(actor, DID), "internalError");
  }

  @Test void subjectMustEqualRequestedDidEvenWhenDocumentHashMatches() {
    byte[] raw = Json.write(Map.of("id", "did:example:other")).getBytes(StandardCharsets.UTF_8);
    String other = Digests.sha256(raw);
    row.put("document_hash", other);
    when(artifacts.read(other)).thenReturn(raw);
    when(chain.call(anyString(), anyString(), anyList()))
        .thenReturn(List.of("owner", 1L, true, 7L, other, "key", 2L));
    error(service.resolve(actor, DID), "internalError");
  }

  @Test void deactivationIsBooleanTrueAndHistoricalDocumentRemainsReadable() {
    row.put("state", "DEACTIVATED");
    when(chain.call(anyString(), anyString(), anyList()))
        .thenReturn(List.of("owner", 1L, false, 7L, hash, "key", 2L));
    var result = Json.tree(Json.write(service.resolve(actor, DID)));
    assertTrue(result.path("didDocumentMetadata").path("deactivated").asBoolean());
    assertEquals(DID, result.path("didDocument").path("id").asText());
  }

  @Test void historicalResolutionChecksBothLedgerAnchorAndArtifact() {
    when(rows.history(ID)).thenReturn(List.of(Map.of("revision",3L,"state","CONFIRMED","document_hash",hash)));
    when(chain.call(eq(IdentityService.CONTRACT),eq("documents"),eq(List.of("h:"+Digests.sha256(ID),"i:3"))))
        .thenReturn(List.of(hash));
    var value=Json.tree(Json.write(service.resolve(actor,DID,"3")));
    assertEquals("3",value.path("didDocumentMetadata").path("versionId").asText());
    assertEquals(DID,value.path("didDocument").path("id").asText());
    verify(chain).call(IdentityService.CONTRACT,"documents",List.of("h:"+Digests.sha256(ID),"i:3"));
  }

  @Test void unavailableOrUnconfirmedHistoricalVersionCannotResolve() {
    when(rows.history(ID)).thenReturn(List.of(Map.of("revision",3L,"state","PENDING","document_hash",hash)));
    error(service.resolve(actor,DID,"3"),"notFound");
  }

  @Test void alteredHistoricalAnchorFailsClosed() {
    when(rows.history(ID)).thenReturn(List.of(Map.of("revision",3L,"state","CONFIRMED","document_hash",hash)));
    when(chain.call(eq(IdentityService.CONTRACT),eq("documents"),anyList())).thenReturn(List.of("0".repeat(64)));
    error(service.resolve(actor,DID,"3"),"internalError");
  }

  @ParameterizedTest @ValueSource(strings={"0","-1","01","1.0","x","9999999999999999999"})
  void invalidVersionOptionIsRejected(String version) {
    error(service.resolve(actor,DID,version),"invalidOptions");verifyNoInteractions(rows,chain);
  }

  private void error(Map<String, Object> result, String expected) {
    assertEquals(expected, ((Map<?, ?>) result.get("didResolutionMetadata")).get("error"));
    assertNull(result.get("didDocument"));
    assertEquals(Map.of(), result.get("didDocumentMetadata"));
  }
}

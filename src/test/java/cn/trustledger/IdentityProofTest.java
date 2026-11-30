package cn.trustledger;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;
import cn.trustledger.iam.domain.Actor;
import cn.trustledger.iam.port.IamRepository;
import cn.trustledger.identity.application.IdentityService;
import cn.trustledger.identity.port.IdentityRepository;
import cn.trustledger.platform.application.Json;
import cn.trustledger.platform.domain.*;
import cn.trustledger.platform.port.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.junit.jupiter.api.*;

class IdentityProofTest {
  final String id="12345678-1234-4321-abcd-123456789abc",did="did:trustledger:"+"a".repeat(64)+":identity:"+id;
  final Actor owner=new Actor("owner","owner","ADMIN",1L,"account-key",true,"CONFIRMED","0x1");
  final String nonce="Abcdefg0123456789";
  IdentityService identities; KeyVault keys; Blockchain chain; Map<String,Object> row;
  @BeforeEach void setup() {
    var repository=mock(IdentityRepository.class);keys=mock(KeyVault.class);chain=mock(Blockchain.class);
    var artifacts=mock(Artifacts.class);byte[] bytes=Json.write(Map.of("id",did)).getBytes(StandardCharsets.UTF_8);String hash=Digests.sha256(bytes);
    row=new HashMap<>(Map.of("id",id,"did",did,"org",1L,"owner","owner","state","ACTIVE","revision",1L,
        "key_revision",1L,"key_id","identity-key","document_hash",hash));
    when(repository.get(id)).thenReturn(row);when(repository.byDid(did)).thenReturn(row);when(artifacts.read(hash)).thenReturn(bytes);
    when(chain.call(anyString(),eq("current"),anyList())).thenReturn(List.of("owner",1,true,1,hash,"key",1));
    when(keys.sign(eq("identity-key"),anyString())).thenReturn("00".repeat(64)+"1b");
    identities=new IdentityService(repository,mock(IamRepository.class),keys,artifacts,mock(ChainCommands.class),chain,mock(AuditLog.class));
  }
  @Test void proofBindsDidKidPurposeAudienceNonceAndShortExpiry() {
    String jwt=identities.proof(owner,id,"urn:test:verifier",nonce).get("jwt").toString();String[] pieces=jwt.split("\\.");
    var decoder=Base64.getUrlDecoder();var header=Json.tree(new String(decoder.decode(pieces[0])));var payload=Json.tree(new String(decoder.decode(pieces[1])));
    assertEquals("ES256K",header.path("alg").asText());assertEquals(did+"#key-1",header.path("kid").asText());
    assertEquals(did,payload.path("iss").asText());assertEquals(nonce,payload.path("nonce").asText());
    assertEquals("urn:test:verifier",payload.path("aud").asText());assertEquals("urn:trustledger:did-control-proof",payload.path("purpose").asText());
    assertEquals(300,payload.path("exp").asLong()-payload.path("iat").asLong());assertEquals(64,decoder.decode(pieces[2]).length);
    verify(keys).sign("identity-key",Digests.sha256(pieces[0]+"."+pieces[1]));
  }
  @Test void anotherOwnerCannotUseAnIdentitySigningKey() {
    row.put("owner","someone-else");assertEquals(403,assertThrows(Problem.class,()->identities.proof(owner,id,"urn:test",nonce)).status);
    verifyNoInteractions(keys);
  }
  @Test void deactivatedAndPendingIdentitiesCannotSign() {
    row.put("state","DEACTIVATED");assertThrows(Problem.class,()->identities.proof(owner,id,"urn:test",nonce));
    row.put("state","ACTIVE");row.put("pending_operation","pending");assertThrows(Problem.class,()->identities.proof(owner,id,"urn:test",nonce));
    verifyNoInteractions(keys);
  }
  @Test void failedLedgerVerificationCannotSign() {
    when(chain.call(anyString(),anyString(),anyList())).thenThrow(new IllegalStateException("offline"));
    assertThrows(Problem.class,()->identities.proof(owner,id,"urn:test",nonce));verifyNoInteractions(keys);
  }
  @Test void missingAudienceAndWeakChallengeAreRejected() {
    assertThrows(Problem.class,()->identities.proof(owner,id,null,nonce));
    assertThrows(Problem.class,()->identities.proof(owner,id,"urn:test","short"));verifyNoInteractions(keys);
  }
}

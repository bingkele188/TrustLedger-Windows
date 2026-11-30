package cn.trustledger;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import cn.trustledger.identity.api.DidResolutionController;
import cn.trustledger.identity.application.IdentityService;
import cn.trustledger.iam.application.IamService;
import cn.trustledger.iam.domain.Actor;
import java.util.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;

class DidHttpBindingTest {
  final String did="did:trustledger:"+"a".repeat(64)+":identity:12345678-1234-4321-abcd-123456789abc";
  IdentityService identities; IamService iam; MockMvc mvc; Actor actor;
  final UsernamePasswordAuthenticationToken principal=UsernamePasswordAuthenticationToken.authenticated("tester","",List.of());
  @BeforeEach void setup() {
    identities=mock(IdentityService.class);iam=mock(IamService.class);
    actor=new Actor("user","tester","ADMIN",1L,"key",true,"CONFIRMED","0x123");
    when(iam.actor("tester")).thenReturn(actor);
    mvc=MockMvcBuilders.standaloneSetup(new DidResolutionController(identities,iam)).build();
    when(identities.resolve(actor,did,null)).thenReturn(Map.of("didResolutionMetadata",Map.of(),"didDocument",Map.of("id",did),
        "didDocumentMetadata",Map.of("versionId","1","deactivated",false)));
  }
  @Test void envelopeUsesStandardFieldsAndCannotBeCached() throws Exception {
    mvc.perform(get("/1.0/identifiers/"+did).principal(principal).accept("application/json"))
        .andExpect(status().isOk()).andExpect(jsonPath("$.didDocument.id").value(did))
        .andExpect(jsonPath("$.didDocumentMetadata.versionId").value("1"))
        .andExpect(header().string("Cache-Control","no-store"));
  }
  @Test void didJsonIsTheDocumentRatherThanAResolutionEnvelope() throws Exception {
    mvc.perform(get("/1.0/identifiers/"+did).principal(principal).accept("application/did+json"))
        .andExpect(status().isOk()).andExpect(content().contentType("application/did+json"))
        .andExpect(jsonPath("$.id").value(did)).andExpect(jsonPath("$.didDocument").doesNotExist());
  }
  @Test void unsupportedRepresentationIsExplicit() throws Exception {
    mvc.perform(get("/1.0/identifiers/"+did).principal(principal).accept("application/did+cbor"))
        .andExpect(status().isNotAcceptable()).andExpect(jsonPath("$.didResolutionMetadata.error").value("representationNotSupported"));
    verifyNoInteractions(identities);
  }
  @Test void weightedAcceptNegotiatesSupportedType() throws Exception {
    mvc.perform(get("/1.0/identifiers/"+did).principal(principal)
        .header("Accept","text/html, application/json;q=0.5, application/did+json;q=0.9"))
        .andExpect(status().isOk()).andExpect(content().contentType("application/did+json"));
  }
  @Test void zeroQualityDoesNotSelectRepresentation() throws Exception {
    mvc.perform(get("/1.0/identifiers/"+did).principal(principal).header("Accept","application/did+json;q=0"))
        .andExpect(status().isNotAcceptable());
  }
  @Test void rawRepresentationDoesNotHideDeactivation() throws Exception {
    when(identities.resolve(actor,did,null)).thenReturn(Map.of("didResolutionMetadata",Map.of(),"didDocument",Map.of("id",did),
        "didDocumentMetadata",Map.of("versionId","2","deactivated",true)));
    mvc.perform(get("/1.0/identifiers/"+did).principal(principal).accept("application/did+json"))
        .andExpect(status().isGone()).andExpect(jsonPath("$.didDocumentMetadata.deactivated").value(true));
  }
  @ParameterizedTest @CsvSource({"invalidDid,400","invalidOptions,400","notFound,404","methodNotSupported,501","internalError,503"})
  void didErrorsHaveCorrespondingHttpStatuses(String error,int status) throws Exception {
    Map<String,Object> result=new LinkedHashMap<>();result.put("didResolutionMetadata",Map.of("error",error));
    result.put("didDocument",null);result.put("didDocumentMetadata",Map.of());
    when(identities.resolve(actor,did,null)).thenReturn(result);
    mvc.perform(get("/1.0/identifiers/"+did).principal(principal))
        .andExpect(status().is(status)).andExpect(jsonPath("$.didResolutionMetadata.error").value(error));
  }
}

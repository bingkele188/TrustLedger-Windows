package cn.trustledger.identity.api;

import cn.trustledger.iam.application.IamService;
import cn.trustledger.identity.application.IdentityService;
import java.util.*;
import org.springframework.http.*;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

/** Authenticated DID Resolution HTTP binding; the method's organization boundary is preserved. */
@RestController
@RequestMapping("/1.0/identifiers")
public class DidResolutionController {
  private final IdentityService identities;
  private final IamService iam;
  public DidResolutionController(IdentityService identities,IamService iam){this.identities=identities;this.iam=iam;}

  @GetMapping("/{did}")
  public ResponseEntity<?> resolve(Authentication authentication,@PathVariable String did,
      @RequestParam(required=false) String versionId,
      @RequestHeader(value="Accept",defaultValue="application/json") String accept) {
    MediaType chosen=negotiate(accept);
    if(chosen==null) {
      Map<String,Object> failure=new LinkedHashMap<>();
      failure.put("didResolutionMetadata",Map.of("error","representationNotSupported"));
      failure.put("didDocument",null);failure.put("didDocumentMetadata",Map.of());
      return response(406,MediaType.APPLICATION_JSON,failure);
    }
    var result=identities.resolve(iam.actor(authentication.getName()),did,versionId);
    Object error=((Map<?,?>)result.get("didResolutionMetadata")).get("error");
    if(error!=null) {
      int status=switch(error.toString()) {
        case "invalidDid","invalidOptions" -> 400;
        case "notFound" -> 404;
        case "methodNotSupported" -> 501;
        default -> 503;
      };
      return response(status,MediaType.APPLICATION_JSON,result);
    }
    if(chosen.getSubtype().equals("did+json")) {
      if(Boolean.TRUE.equals(((Map<?,?>)result.get("didDocumentMetadata")).get("deactivated")))
        return response(410,MediaType.APPLICATION_JSON,result);
      return response(200,chosen,result.get("didDocument"));
    }
    return response(200,MediaType.APPLICATION_JSON,result);
  }
  private MediaType negotiate(String accept) {
    try {
      var types=new ArrayList<>(MediaType.parseMediaTypes(accept));
      types.sort(Comparator.comparingDouble(MediaType::getQualityValue).reversed());
      for(var type:types) {
        if(type.getQualityValue()<=0)continue;
        if(type.getType().equals("application")&&type.getSubtype().equals("did+json"))return MediaType.parseMediaType("application/did+json");
        if(type.isCompatibleWith(MediaType.APPLICATION_JSON))return MediaType.APPLICATION_JSON;
      }
    } catch(IllegalArgumentException ignored) { }
    return null;
  }
  private ResponseEntity<?> response(int status,MediaType media,Object body) {
    return ResponseEntity.status(status).contentType(media).cacheControl(CacheControl.noStore())
        .header("Vary","Accept").body(body);
  }
}

package cn.trustledger.identity.api;

import cn.trustledger.iam.application.IamService;
import cn.trustledger.identity.application.IdentityService;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/identities")
public class IdentityController {
  private final IdentityService service;
  private final IamService iam;

  public IdentityController(IdentityService s, IamService i) {
    service = s;
    iam = i;
  }

  public record Change(long revision, String description) {}
  public record Proof(String audience, String nonce) {}

  @GetMapping
  public Object list(Authentication a) {
    return service.list(iam.actor(a.getName()));
  }

  @GetMapping("/resolve")
  public Object resolve(Authentication a, @RequestParam String did, @RequestParam(required=false) String versionId) {
    return service.resolve(iam.actor(a.getName()), did, versionId);
  }

  @GetMapping("/resolve-representation")
  public Object representation(Authentication a,@RequestParam String did,
      @RequestParam(required=false) String versionId,
      @RequestParam(defaultValue="application/did+json") String accept) {
    return service.resolveRepresentation(iam.actor(a.getName()),did,versionId,accept);
  }

  @PostMapping("/{id}/proof")
  public Object proof(Authentication a,@PathVariable String id,@RequestBody Proof proof) {
    return service.proof(iam.actor(a.getName()),id,proof.audience(),proof.nonce());
  }

  @GetMapping("/{id}")
  public Object get(Authentication a, @PathVariable String id) {
    return service.get(iam.actor(a.getName()), id);
  }

  @PostMapping("/{id}/document")
  public Object update(Authentication a, @PathVariable String id, @RequestBody Change c) {
    return service.update(iam.actor(a.getName()), id, c.revision(), c.description(), false, false);
  }

  @PostMapping("/{id}/rotate")
  public Object rotate(Authentication a, @PathVariable String id, @RequestBody Change c) {
    return service.update(iam.actor(a.getName()), id, c.revision(), c.description(), true, false);
  }

  @PostMapping("/{id}/deactivate")
  public Object deactivate(Authentication a, @PathVariable String id, @RequestBody Change c) {
    return service.update(iam.actor(a.getName()), id, c.revision(), "", false, true);
  }
}

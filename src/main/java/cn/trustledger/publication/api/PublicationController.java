package cn.trustledger.publication.api;

import cn.trustledger.iam.application.IamService;
import cn.trustledger.publication.application.PublicationService;
import cn.trustledger.verification.application.VerificationService;
import java.util.Map;
import org.springframework.http.*;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/api")
public class PublicationController {
  private final PublicationService service;
  private final VerificationService verify;
  private final IamService iam;

  public PublicationController(PublicationService s, VerificationService v, IamService i) {
    service = s;
    verify = v;
    iam = i;
  }

  @GetMapping("/publications")
  public Object list(Authentication a) {
    return service.list(iam.actor(a.getName()));
  }

  @PostMapping("/analyses/{id}/publish")
  public Object publish(Authentication a, @PathVariable String id) {
    return service.publish(iam.actor(a.getName()), id);
  }

  @PostMapping("/publications/{id}/revoke")
  public Object revoke(
      Authentication a, @PathVariable String id, @RequestBody Map<String, String> body) {
    return service.revoke(iam.actor(a.getName()), id, body.get("reason"));
  }

  @GetMapping("/publications/{id}/verify")
  public Object record(Authentication a, @PathVariable String id) {
    return verify.verify(iam.actor(a.getName()), id, null);
  }

  @PostMapping(value = "/publications/{id}/verify", consumes = "multipart/form-data")
  public Object file(Authentication a, @PathVariable String id, @RequestParam MultipartFile file)
      throws Exception {
    return verify.verify(iam.actor(a.getName()), id, file.getBytes());
  }

  @GetMapping("/publications/{id}/evidence.zip")
  public ResponseEntity<byte[]> export(Authentication a, @PathVariable String id) throws Exception {
    return ResponseEntity.ok()
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .header("Content-Disposition", "attachment; filename=\"trustledger-evidence.zip\"")
        .body(verify.export(iam.actor(a.getName()), id));
  }
}

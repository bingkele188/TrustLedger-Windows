package cn.trustledger.scan.api;

import cn.trustledger.iam.application.IamService;
import cn.trustledger.scan.application.ScanService;
import org.springframework.http.*;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api")
public class ScanController {
  private final ScanService service;
  private final IamService iam;

  public ScanController(ScanService s, IamService i) {
    service = s;
    iam = i;
  }

  public record Review(boolean approved, String note) {}

  @GetMapping("/analyses")
  public Object list(Authentication a, @RequestParam(defaultValue = "") String version) {
    return service.list(iam.actor(a.getName()), version);
  }

  @GetMapping("/analyses/{id}")
  public Object detail(Authentication a, @PathVariable String id) {
    return service.detail(iam.actor(a.getName()), id);
  }

  @PostMapping("/versions/{id}/analyze")
  public Object analyze(Authentication a, @PathVariable String id) {
    return service.rescan(iam.actor(a.getName()), id);
  }

  @PostMapping("/analyses/{id}/review")
  public Object review(Authentication a, @PathVariable String id, @RequestBody Review r) {
    return service.review(iam.actor(a.getName()), id, r.approved(), r.note());
  }

  @GetMapping("/analyses/{id}/files/{type}")
  public ResponseEntity<byte[]> file(
      Authentication a, @PathVariable String id, @PathVariable String type) {
    return ResponseEntity.ok()
        .contentType(MediaType.APPLICATION_OCTET_STREAM)
        .header(
            "Content-Disposition",
            "attachment; filename=\""
                + id
                + "-"
                + type
                + (type.equals("original") ? ".bin" : ".json")
                + "\"")
        .body(service.file(iam.actor(a.getName()), id, type));
  }
}

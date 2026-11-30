package cn.trustledger.software.api;

import cn.trustledger.iam.application.IamService;
import cn.trustledger.scan.application.ScanService;
import cn.trustledger.software.application.SoftwareService;
import java.util.*;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.multipart.MultipartFile;

@RestController
@RequestMapping("/api/software")
public class SoftwareController {
  private final SoftwareService service;
  private final IamService iam;
  private final ScanService scans;

  public SoftwareController(SoftwareService s, IamService i, ScanService sc) {
    service = s;
    iam = i;
    scans = sc;
  }

  public record Create(String name, String slug, String ecosystem, String description) {}

  @GetMapping
  public Object list(
      Authentication a,
      @RequestParam(defaultValue = "") String q,
      @RequestParam(defaultValue = "1") int page,
      @RequestParam(defaultValue = "30") int size) {
    return service.list(iam.actor(a.getName()), q, page, size);
  }

  @PostMapping
  public Object create(Authentication a, @RequestBody Create c) {
    return service.create(
        iam.actor(a.getName()),
        c.name(),
        c.slug(),
        c.ecosystem(),
        c.description() == null ? "" : c.description());
  }

  @GetMapping("/{id}")
  public Object detail(Authentication a, @PathVariable String id) {
    return service.get(iam.actor(a.getName()), id);
  }

  @PostMapping(value = "/{id}/versions", consumes = "multipart/form-data")
  public Object upload(
      Authentication a,
      @PathVariable String id,
      @RequestParam String version,
      @RequestParam(defaultValue = "ZIP") String kind,
      @RequestParam MultipartFile file)
      throws Exception {
    var actor = iam.actor(a.getName());
    return scans.uploadAndAnalyze(
        actor, id, version, file.getOriginalFilename(), kind, file.getBytes());
  }
}

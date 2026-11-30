package cn.trustledger.platform.api;

import cn.trustledger.iam.application.IamService;
import cn.trustledger.platform.application.PlatformService;
import java.util.Map;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api")
public class PlatformController {
  private final PlatformService service;
  private final IamService iam;

  public PlatformController(PlatformService s, IamService i) {
    service = s;
    iam = i;
  }

  @GetMapping("/overview")
  public Object overview(Authentication a) {
    return service.overview(iam.actor(a.getName()));
  }

  @GetMapping("/platform")
  public Object details(Authentication a) {
    return service.details(iam.actor(a.getName()));
  }

  @PostMapping("/jobs/{id}/retry")
  public Object retry(Authentication a, @PathVariable String id) {
    service.retryJob(iam.actor(a.getName()), id);
    return Map.of("accepted", true);
  }

  @PostMapping("/commands/{id}/reconcile")
  public Object reconcile(Authentication a, @PathVariable String id) {
    service.retryCommand(iam.actor(a.getName()), id);
    return Map.of("accepted", true);
  }

  @PostMapping("/events/replay")
  public Object replay(Authentication a) {
    service.replay(iam.actor(a.getName()));
    return Map.of("accepted", true);
  }
}

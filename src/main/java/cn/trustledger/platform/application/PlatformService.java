package cn.trustledger.platform.application;

import cn.trustledger.iam.domain.Actor;
import cn.trustledger.platform.domain.Problem;
import cn.trustledger.platform.port.*;
import cn.trustledger.vulnerability.application.VulnerabilityService;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PlatformService {
  private final OverviewRepository overview;
  private final PlatformRepository rows;
  private final JobRepository jobs;
  private final Blockchain chain;
  private final VulnerabilityService vulnerabilities;

  public PlatformService(
      OverviewRepository o,
      PlatformRepository r,
      JobRepository j,
      Blockchain c,
      VulnerabilityService v) {
    overview = o;
    rows = r;
    jobs = j;
    chain = c;
    vulnerabilities = v;
  }

  public Object overview(Actor a) {
    return Map.of(
        "counts",
        overview.counts(a.org()),
        "severity",
        overview.severity(a.org()),
        "ecosystems",
        overview.ecosystems(a.org()),
        "activity",
        overview.activity(a.org()),
        "chain",
        chain.status(),
        "vulnerability",
        vulnerabilities.overview());
  }

  public Object details(Actor a) {
    a.requireRole("ADMIN");
    return Map.of(
        "chain",
        chain.status(),
        "commands",
        rows.commands(),
        "jobs",
        jobs.list(),
        "events",
        rows.events(),
        "cursors",
        rows.cursors(),
        "audit",
        rows.audits());
  }

  @Transactional
  public void retryJob(Actor a, String id) {
    a.requireRole("ADMIN");
    Problem.require(jobs.retry(id) == 1, 409, "仅失败任务可以重试");
  }

  @Transactional
  public void retryCommand(Actor a, String id) {
    a.requireRole("ADMIN");
    var r = rows.commandLock(id);
    Problem.require(
        r != null && "UNKNOWN".equals(r.get("state")), 409, "仅结果待核查的交易可重查；合约拒绝的操作需修正业务后重新提交");
    rows.retry(id);
  }

  @Transactional
  public void replay(Actor a) {
    a.requireRole("ADMIN");
    rows.rewindCursor(chain.network());
  }
}

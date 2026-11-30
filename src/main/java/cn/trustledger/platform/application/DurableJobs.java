package cn.trustledger.platform.application;

import cn.trustledger.platform.domain.Problem;
import cn.trustledger.platform.port.*;
import cn.trustledger.platform.port.JobRepository;
import jakarta.annotation.PreDestroy;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicBoolean;
import org.slf4j.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.annotation.*;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class DurableJobs implements Jobs {
  private final JobRepository rows;
  private final List<JobHandler> handlers;
  private final TransactionTemplate tx;
  private final boolean enabled;
  private final String worker = UUID.randomUUID().toString();
  private final ExecutorService executor = Executors.newFixedThreadPool(2);
  private final ScheduledExecutorService heartbeat = Executors.newScheduledThreadPool(1);
  private final java.util.concurrent.Semaphore slots = new java.util.concurrent.Semaphore(2);
  private static final Logger LOG = LoggerFactory.getLogger(DurableJobs.class);

  public DurableJobs(
      JobRepository r,
      @org.springframework.context.annotation.Lazy List<JobHandler> h,
      PlatformTransactionManager tm,
      @Value("${trustledger.workers-enabled}") boolean enabled) {
    rows = r;
    handlers = h;
    tx = new TransactionTemplate(tm);
    this.enabled = enabled;
  }

  @Transactional(propagation = Propagation.MANDATORY)
  public String enqueue(String kind, String entity) {
    String id = UUID.randomUUID().toString();
    rows.enqueue(id, kind, entity);
    return id;
  }

  @Scheduled(fixedDelay = 1000)
  public void claim() {
    if (!enabled || !slots.tryAcquire()) return;
    try {
      var job =
          tx.execute(
              s -> {
                var r = rows.claim();
                if (r != null) {
                  rows.lease(r.get("id").toString(), worker);
                  r = rows.lock(r.get("id").toString());
                }
                return r;
              });
      if (job == null) {
        slots.release();
        return;
      }
      executor.submit(() -> execute(job));
    } catch (Exception e) {
      slots.release();
      LOG.warn("Claim failed", e);
    }
  }

  private void execute(Map<String, Object> job) {
    String id = Json.str(job, "id"), entity = Json.str(job, "entity");
    long fence = ((Number) job.get("fence")).longValue();
    AtomicBoolean lost = new AtomicBoolean(false);
    ScheduledFuture<?> beat =
        heartbeat.scheduleAtFixedRate(
            () -> {
              try {
                if (rows.heartbeat(id, worker, fence) != 1) lost.set(true);
              } catch (Exception e) {
                lost.set(true);
              }
            },
            5,
            5,
            TimeUnit.SECONDS);
    JobHandler handler =
        handlers.stream().filter(h -> h.kind().equals(job.get("kind"))).findFirst().orElse(null);
    try {
      if (handler == null) throw new JobHandler.PermanentFailure("未知任务类型");
      Runnable check =
          () ->
              Problem.require(
                  !lost.get() && rows.owns(id, worker, fence) == 1, 409, "任务租约已被其他进程接管");
      check.run();
      Map<String, Object> result = handler.execute(entity, check);
      tx.executeWithoutResult(
          s -> {
            rows.lock(id);
            check.run();
            handler.complete(entity, result);
            rows.finish(id, fence, "SUCCEEDED", null, 0);
          });
    } catch (Exception e) {
      LOG.warn("Job {} failed: {}", id, e.toString());
      String reason =
          e instanceof JobHandler.PermanentFailure || e instanceof Problem
              ? e.getMessage()
              : "执行未完成，请检查本机任务日志后重试";
      boolean terminal =
          e instanceof JobHandler.PermanentFailure
              || ((Number) job.get("attempts")).intValue()
                  >= ((Number) job.get("max_attempts")).intValue();
      try {
        tx.executeWithoutResult(
            s -> {
              rows.lock(id);
              if (!lost.get() && rows.owns(id, worker, fence) == 1) {
                rows.finish(
                    id,
                    fence,
                    terminal ? "FAILED" : "QUEUED",
                    reason,
                    Math.min(60, 5 * ((Number) job.get("attempts")).intValue()));
                if (terminal && handler != null) handler.failed(entity, reason);
              }
            });
      } catch (Exception nested) {
        LOG.warn("Job outcome pending after database error", nested);
      }
    } finally {
      beat.cancel(false);
      slots.release();
    }
  }

  @PreDestroy
  public void stop() {
    executor.shutdown();
    try {
      if (!executor.awaitTermination(20, TimeUnit.SECONDS)) executor.shutdownNow();
    } catch (InterruptedException e) {
      executor.shutdownNow();
      Thread.currentThread().interrupt();
    }
    heartbeat.shutdownNow();
  }
}

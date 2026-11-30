package cn.trustledger;

import static org.junit.jupiter.api.Assertions.*;

import cn.trustledger.platform.domain.Digests;
import cn.trustledger.platform.port.*;
import java.util.*;
import java.util.concurrent.*;
import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Tag("database")
@SpringBootTest(
    webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties = {"trustledger.workers-enabled=false", "server.port=0"})
class DatabaseIntegrationTest {
  @Autowired JobRepository jobs;
  @Autowired PlatformRepository platform;
  @Autowired ChainCommands commands;
  @Autowired JdbcTemplate jdbc;
  @Autowired PlatformTransactionManager manager;
  final List<String> ids = new ArrayList<>();

  String id() {
    String id = UUID.randomUUID().toString();
    ids.add(id);
    return id;
  }

  TransactionTemplate tx() {
    return new TransactionTemplate(manager);
  }

  @AfterEach
  void clean() {
    for (String id : ids) {
      jdbc.update("DELETE FROM jobs WHERE id=?", id);
      jdbc.update("DELETE FROM chain_commands WHERE id=? OR entity=?", id, id);
    }
  }

  @Test
  void mandatoryOutboxCannotCommitAlone() {
    assertThrows(
        org.springframework.transaction.IllegalTransactionStateException.class,
        () ->
            commands.enqueue(
                "TEST", id(), null, "OrganizationRegistry", "unused", List.of(), Map.of()));
  }

  @Test
  void outboxAndBusinessWriteRollbackTogether() {
    String op = id(), name = "rollback-" + id();
    assertThrows(
        IllegalStateException.class,
        () ->
            tx().executeWithoutResult(
                    s -> {
                      jdbc.update("INSERT INTO organizations(name) VALUES (?)", name);
                      commands.enqueue(
                          op,
                          "TEST",
                          id(),
                          null,
                          "OrganizationRegistry",
                          "unused",
                          List.of(),
                          Map.of());
                      throw new IllegalStateException("injected failure");
                    }));
    assertEquals(
        0,
        jdbc.queryForObject("SELECT COUNT(*) FROM chain_commands WHERE id=?", Integer.class, op));
    assertEquals(
        0,
        jdbc.queryForObject(
            "SELECT COUNT(*) FROM organizations WHERE name=?", Integer.class, name));
  }

  @Test
  void skipLockedAllowsAnotherWorkerToClaim() throws Exception {
    String a = id(), b = id();
    jobs.enqueue(a, "TEST", id());
    jobs.enqueue(b, "TEST", id());
    CountDownLatch locked = new CountDownLatch(1), release = new CountDownLatch(1);
    ExecutorService executor = Executors.newSingleThreadExecutor();
    Future<?> holder =
        executor.submit(
            () ->
                tx().executeWithoutResult(
                        s -> {
                          jobs.lock(a);
                          locked.countDown();
                          try {
                            assertTrue(release.await(5, TimeUnit.SECONDS));
                          } catch (InterruptedException e) {
                            throw new RuntimeException(e);
                          }
                        }));
    try {
      assertTrue(locked.await(5, TimeUnit.SECONDS));
      assertEquals(b, tx().execute(s -> jobs.claim().get("id")));
    } finally {
      release.countDown();
      holder.get(5, TimeUnit.SECONDS);
      executor.shutdownNow();
    }
  }

  @Test
  void expiredLeaseGetsNewFenceAndRejectsOldCompletion() {
    String id = id();
    jobs.enqueue(id, "TEST", id());
    tx().executeWithoutResult(s -> jobs.lease(id, "worker-old"));
    long old = ((Number) jobs.lock(id).get("fence")).longValue();
    jdbc.update(
        "UPDATE jobs SET lease_until=TIMESTAMPADD(SECOND,-1,CURRENT_TIMESTAMP(6)) WHERE id=?", id);
    assertEquals(id, tx().execute(s -> jobs.claim().get("id")));
    tx().executeWithoutResult(s -> jobs.lease(id, "worker-new"));
    long current = ((Number) jobs.lock(id).get("fence")).longValue();
    assertEquals(old + 1, current);
    assertEquals(0, jobs.finish(id, old, "SUCCEEDED", null, 0));
    assertEquals(0, jobs.heartbeat(id, "worker-old", old));
    assertEquals(1, jobs.owns(id, "worker-new", current));
    assertEquals(1, jobs.finish(id, current, "SUCCEEDED", null, 0));
  }

  @Test
  void expiredLeaseCannotBeExtendedByOldWorker() {
    String id = id();
    jobs.enqueue(id, "TEST", id());
    jobs.lease(id, "expired");
    long f = ((Number) jobs.lock(id).get("fence")).longValue();
    jdbc.update(
        "UPDATE jobs SET lease_until=TIMESTAMPADD(SECOND,-1,CURRENT_TIMESTAMP(6)) WHERE id=?", id);
    assertEquals(0, jobs.heartbeat(id, "expired", f));
    assertEquals(0, jobs.owns(id, "expired", f));
  }

  @Test
  void eventIdentityDeduplicatesExactReplay() {
    String network = Digests.sha256(id()), hash = "0x" + Digests.sha256(id());
    Map<String, Object> row = new HashMap<>();
    row.put("network", network);
    row.put("tx", hash);
    row.put("ordinal", 0);
    row.put("contract", "0x" + "1".repeat(40));
    row.put("block", 1);
    row.put("topics", "[]");
    row.put("data", "0x");
    try {
      platform.event(row);
      platform.event(row);
      assertEquals(
          1,
          jdbc.queryForObject(
              "SELECT COUNT(*) FROM chain_events WHERE network=?", Integer.class, network));
    } finally {
      jdbc.update("DELETE FROM chain_events WHERE network=?", network);
    }
  }

  @Test
  void cursorAdvancementRejectsStaleWriter() {
    String network = Digests.sha256(id());
    try {
      platform.cursorInit(network);
      assertEquals(1, platform.advance(network, 0, 1));
      assertEquals(0, platform.advance(network, 0, 2));
      assertEquals(1, platform.cursor(network));
    } finally {
      jdbc.update("DELETE FROM chain_cursors WHERE network=?", network);
    }
  }
}

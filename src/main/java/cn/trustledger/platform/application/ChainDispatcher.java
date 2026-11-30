package cn.trustledger.platform.application;

import cn.trustledger.iam.port.IamRepository;
import cn.trustledger.platform.domain.*;
import cn.trustledger.platform.port.*;
import cn.trustledger.platform.port.PlatformRepository;
import java.util.*;
import org.slf4j.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

@Service
public class ChainDispatcher {
  private final PlatformRepository rows;
  private final Blockchain chain;
  private final IamRepository iam;
  private final List<ChainProjection> projections;
  private final TransactionTemplate tx;
  private final boolean enabled;
  private final String worker = UUID.randomUUID().toString();
  private static final Logger LOG = LoggerFactory.getLogger(ChainDispatcher.class);

  public ChainDispatcher(
      PlatformRepository r,
      Blockchain c,
      IamRepository i,
      @org.springframework.context.annotation.Lazy List<ChainProjection> p,
      PlatformTransactionManager tm,
      @Value("${trustledger.workers-enabled}") boolean enabled) {
    rows = r;
    chain = c;
    iam = i;
    projections = p;
    tx = new TransactionTemplate(tm);
    this.enabled = enabled;
  }

  @Scheduled(fixedDelay = 700)
  public void dispatch() {
    if (!enabled) return;
    Map<String, Object> command =
        tx.execute(
            s -> {
              var c = rows.claimCommand();
              if (c != null) {
                rows.leaseCommand(c.get("id").toString(), worker);
                c = rows.commandLock(c.get("id").toString());
              }
              return c;
            });
    if (command == null) return;
    String id = Json.str(command, "id"),
        kind = Json.str(command, "kind"),
        entity = Json.str(command, "entity"),
        contract = Json.str(command, "contract_name");
    long fence = ((Number) command.get("fence")).longValue();
    try {
      String key =
          command.get("actor") == null
              ? chain.rootKey()
              : iam.actor(command.get("actor").toString()).keyId();
      String actor =
          command.get("actor") == null ? "" : iam.actor(command.get("actor").toString()).address();
      Blockchain.Receipt receipt =
          chain.applied(
              contract,
              Json.str(command, "operation_hash"),
              actor,
              Json.str(command, "method"),
              arguments(command));
      if (receipt == null) {
        List<String> args = new ArrayList<>();
        args.add("h:" + command.get("operation_hash"));
        Json.tree(command.get("args").toString()).forEach(n -> args.add(n.asText()));
        receipt = chain.send(contract, Json.str(command, "method"), key, args);
      }
      Blockchain.Receipt result = receipt;
      tx.executeWithoutResult(
          s -> {
            var current = rows.commandLock(id);
            if ("SENDING".equals(current.get("state"))
                && ((Number) current.get("fence")).longValue() == fence) {
              project(command);
              rows.finish(id, fence, "CONFIRMED", result.tx(), result.block(), null, 0);
            }
          });
    } catch (Exception e) {
      boolean rejected = e instanceof Blockchain.Rejected;
      String reason = rejected ? e.getMessage() : "链上确认暂不可用，将按同一操作编号核查";
      LOG.warn("Chain command {} {}: {}", id, rejected ? "rejected" : "uncertain", e.toString());
      tx.executeWithoutResult(
          s -> {
            var current = rows.commandLock(id);
            if (!"SENDING".equals(current.get("state"))
                || ((Number) current.get("fence")).longValue() != fence) return;
            rows.finish(
                id,
                fence,
                rejected ? "FAILED" : "UNKNOWN",
                null,
                null,
                reason,
                Math.min(60, 2 * ((Number) command.get("attempts")).intValue()));
            if (rejected)
              for (var p : projections) if (p.supports(kind)) p.failed(kind, entity, reason);
          });
    }
  }

  private List<String> arguments(Map<String, Object> command) {
    List<String> result = new ArrayList<>();
    Json.tree(command.get("args").toString()).forEach(n -> result.add(n.asText()));
    return result;
  }

  private void project(Map<String, Object> c) {
    String kind = Json.str(c, "kind"), entity = Json.str(c, "entity");
    if (kind.equals("MEMBER")) {
      iam.chainConfirmed(entity);
      return;
    }
    boolean handled = false;
    for (var p : projections)
      if (p.supports(kind)) {
        p.confirmed(kind, entity, Json.map(Json.str(c, "projection")));
        handled = true;
      }
    if (!handled) throw new IllegalStateException("未注册投影: " + kind);
  }

  @Scheduled(fixedDelay = 1800)
  public void backfill() {
    if (!enabled) return;
    try {
      String network = chain.network();
      rows.cursorInit(network);
      long cursor = rows.cursor(network), height = chain.height();
      for (long block = cursor; block <= Math.min(height, cursor + 19); block++) {
        long b = block;
        List<Blockchain.Event> events = chain.events(b);
        tx.executeWithoutResult(
            s -> {
              for (var event : events) {
                String op = event.operationHash();
                Map<String, Object> entry = new HashMap<>();
                entry.put("network", network);
                entry.put("tx", event.tx());
                entry.put("ordinal", event.ordinal());
                entry.put("contract", event.contract());
                entry.put("block", b);
                entry.put("topics", Json.write(event.topics()));
                entry.put("data", event.data());
                entry.put("op", op);
                rows.event(entry);
                if (op != null) {
                  var command = rows.commandByOperation(op);
                  if (command != null
                      && chain
                          .address(Json.str(command, "contract_name"))
                          .equalsIgnoreCase(event.contract())) {
                    var locked = rows.commandLock(Json.str(command, "id"));
                    if (!"CONFIRMED".equals(locked.get("state"))) {
                      String expectedActor =
                          locked.get("actor") == null
                              ? ""
                              : iam.actor(locked.get("actor").toString()).address();
                      try {
                        var applied =
                            chain.applied(
                                Json.str(locked, "contract_name"),
                                op,
                                expectedActor,
                                Json.str(locked, "method"),
                                arguments(locked));
                        if (applied != null && applied.tx().equals(event.tx())) {
                          project(locked);
                          rows.reconciled(Json.str(locked, "id"), event.tx(), b);
                        }
                      } catch (Blockchain.Rejected conflict) {
                        // Preserve the raw event. The command dispatcher records the explicit
                        // rejection.
                        LOG.warn("Operation {} cannot reconcile: {}", op, conflict.getMessage());
                      }
                    }
                  }
                }
              }
              Problem.require(rows.advance(network, b, b + 1) == 1, 409, "回补游标已被其他工作线程推进");
            });
      }
    } catch (Exception e) {
      LOG.debug("Backfill pending: {}", e.toString());
    }
  }
}

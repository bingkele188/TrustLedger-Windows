package cn.trustledger.platform.application;

import cn.trustledger.platform.domain.Digests;
import cn.trustledger.platform.port.ChainCommands;
import cn.trustledger.platform.port.PlatformRepository;
import java.util.*;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.*;

@Service
public class CommandSubmission implements ChainCommands {
  private final PlatformRepository rows;

  public CommandSubmission(PlatformRepository r) {
    rows = r;
  }

  @Override
  @Transactional(propagation = Propagation.MANDATORY)
  public String enqueue(
      String kind,
      String entity,
      String actor,
      String contract,
      String method,
      List<String> args,
      Map<String, Object> projection) {
    return enqueue(
        UUID.randomUUID().toString(), kind, entity, actor, contract, method, args, projection);
  }

  @Transactional(propagation = Propagation.MANDATORY)
  public String enqueue(
      String id,
      String kind,
      String entity,
      String actor,
      String contract,
      String method,
      List<String> args,
      Map<String, Object> projection) {
    Map<String, Object> r = new LinkedHashMap<>();
    r.put("id", id);
    r.put("operation_hash", Digests.sha256(id));
    r.put("kind", kind);
    r.put("entity", entity);
    r.put("actor", actor);
    r.put("contract_name", contract);
    r.put("method", method);
    r.put("args", Json.write(args));
    r.put("projection", Json.write(projection));
    rows.enqueue(r);
    return id;
  }
}

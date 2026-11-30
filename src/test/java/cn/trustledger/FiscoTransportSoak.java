package cn.trustledger;

import cn.trustledger.platform.adapter.chain.FiscoRpc;
import cn.trustledger.platform.application.Json;
import java.nio.file.*;
import java.time.Instant;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/** Explicit opt-in real-node transport run; never part of the default unit suite. */
public class FiscoTransportSoak {
  public static void main(String[] args) throws Exception {
    Path root = Path.of(args[0]); int seconds=Integer.parseInt(args[1]);
    FiscoRpc rpc=new FiscoRpc(root.resolve("runtime"));
    long start=System.nanoTime(), end=start+TimeUnit.SECONDS.toNanos(seconds);
    AtomicLong ok=new AtomicLong(), failures=new AtomicLong(), maxMicros=new AtomicLong();
    Queue<String> errors=new ConcurrentLinkedQueue<>();
    try(var pool=Executors.newFixedThreadPool(8)) {
      List<Future<?>> tasks=new ArrayList<>();
      for(int i=0;i<8;i++) tasks.add(pool.submit(() -> {
        while(System.nanoTime()<end) {
          long t=System.nanoTime();
          try {
            var value=rpc.read("getBlockNumber",List.of("group0",""));
            if(!value.isIntegralNumber()||value.longValue()<0) throw new IllegalStateException("Invalid height");
            ok.incrementAndGet();
          } catch(Exception e) {
            failures.incrementAndGet(); if(errors.size()<10) {
              Throwable cause=e;StringBuilder detail=new StringBuilder();
              while(cause!=null) {detail.append(cause.getClass().getSimpleName()).append(':').append(cause.getMessage()).append("; ");cause=cause.getCause();}
              errors.add(detail.toString());System.err.println(detail);
            }
          }
          maxMicros.accumulateAndGet((System.nanoTime()-t)/1000,Math::max);
          try { Thread.sleep(80); } catch(InterruptedException e) { Thread.currentThread().interrupt();return; }
        }
      }));
      for(var task:tasks) task.get();
    }
    Map<String,Object> result=new LinkedHashMap<>();
    result.put("checkedAt",Instant.now().toString());result.put("transport","JDK HTTPS mTLS and per-node certificate pinning");
    result.put("durationSeconds",(System.nanoTime()-start)/1e9);result.put("workers",8);result.put("success",ok.get());
    result.put("failures",failures.get());result.put("maxMillis",maxMicros.get()/1000.0);result.put("errors",errors);
    long minimumSuccess=Math.min(10000,seconds*10L);
    result.put("minimumSuccess",minimumSuccess);
    result.put("result", failures.get()==0&&ok.get()>minimumSuccess?"PASS":"FAIL");
    result.put("scope","Local five-node FISCO network; read RPC concurrency, no claim of unbounded stability");
    Files.writeString(root.resolve("docs/evidence/fisco-https-soak.json"),Json.write(result));
    System.out.println(Json.write(result));
    if(!"PASS".equals(result.get("result")))System.exit(1);
  }
}

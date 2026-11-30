package cn.trustledger.platform.adapter.chain;

import cn.trustledger.identity.adapter.persistence.IdentityMapper;
import cn.trustledger.platform.application.*;
import cn.trustledger.platform.domain.Digests;
import cn.trustledger.platform.port.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.TimeUnit;
import org.springframework.stereotype.Component;

@Component
public class FabricIdentityLedger {
  private final PathsConfig paths;
  private final FiscoBlockchain mirror;
  private final Artifacts artifacts;
  private final String genesis;

  public FabricIdentityLedger(PathsConfig paths, FiscoBlockchain mirror, IdentityMapper identities, Artifacts artifacts) throws Exception {
    this.paths=paths;this.mirror=mirror;this.artifacts=artifacts;
    var config=Json.map(Files.readString(paths.runtime.resolve("fabric/gateway.json")));
    genesis=config.get("genesisSha256").toString();
    var expected=Map.of("network",mirror.network(),"mirror",mirror.address("SoftwareIdentityRegistry"));
    var current=request("Configuration",List.of(""),"admin",false).get("result");
    if(current==null) {
      RuntimeException failure=null;
      for(int attempt=0;attempt<5;attempt++) {
        try{request("Configure",List.of(Json.write(expected)),"admin",true);failure=null;break;}
        catch(Blockchain.Rejected e){throw e;}
        catch(RuntimeException e){failure=e;Thread.sleep(1000);}
      }
      if(failure!=null)throw failure;
    }else if(!expected.equals(current))throw new IllegalStateException("Fabric binding differs from existing FISCO network");
    migrate(identities);
  }

  public String network(){return genesis;}

  public Map<String,Object> request(String function,List<String> args,String actor,boolean submit) {
    Path output=null;
    Process process=null;
    try {
      output=Files.createTempFile(paths.runtime.resolve("fabric"),"gateway-",".json");
      var builder=new ProcessBuilder(paths.root.resolve("fabric/bin/gateway").toString(),paths.runtime.resolve("fabric/gateway.json").toString())
          .directory(paths.root.toFile()).redirectErrorStream(true).redirectOutput(output.toFile());
      builder.environment().keySet().removeIf(k->k.startsWith("TRUSTLEDGER_"));
      process=builder.start();
      try(var input=process.getOutputStream()) {input.write(Json.write(Map.of("function",function,"args",args,"actor",actor.toLowerCase(Locale.ROOT),"submit",submit)).getBytes(StandardCharsets.UTF_8));}
      if(!process.waitFor(35,TimeUnit.SECONDS)){process.destroyForcibly();process.waitFor();throw new IllegalStateException("Fabric confirmation timeout");}
      if(Files.size(output)>4*1024*1024)throw new IllegalStateException("Fabric response too large");
      var result=Json.map(Files.readString(output));
      if(process.exitValue()!=0||result.containsKey("error")) {
        String error=Objects.toString(result.get("error"),"Fabric request failed");
        if(Boolean.TRUE.equals(result.get("rejected")))throw new Blockchain.Rejected(error);
        throw new IllegalStateException(error);
      }
      return result;
    } catch(Blockchain.Rejected e){throw e;
    } catch(Exception e){if(e instanceof InterruptedException)Thread.currentThread().interrupt();throw new IllegalStateException("Fabric request not confirmed",e);
    } finally {if(process!=null&&process.isAlive())process.destroyForcibly();if(output!=null)try{Files.deleteIfExists(output);}catch(Exception ignored){}}
  }

  @SuppressWarnings("unchecked")
  public Map<String,Object> read(String id){return (Map<String,Object>)request("Read",List.of(id),"admin",false).get("result");}
  @SuppressWarnings("unchecked")
  public Map<String,Object> operation(String op){return (Map<String,Object>)request("Operation",List.of(op),"admin",false).get("result");}
  public Map<String,Object> status(){return request("__status",List.of(),"admin",false);}

  public static String payload(String method,List<String> args){return Digests.sha256(method+"\n"+String.join("\n",args));}

  public boolean applied(String op,String actor,String method,List<String> args){
    var r=operation(op);if(r==null)return false;
    if(!actor.equalsIgnoreCase(r.get("actor").toString())||!payload(method,args).equals(r.get("digest")))
      throw new Blockchain.Rejected("Fabric operation actor or payload conflict");
    return true;
  }

  public Map<String,Object> apply(String method,String actor,List<String> args) {
    String op=args.get(0).substring(2);
    if(applied(op,actor,method,args.subList(1,args.size())))return operation(op);
    long org=((Number)mirror.call("OrganizationRegistry","organization",List.of("a:"+actor)).get(0)).longValue();
    long role=((Number)mirror.call("OrganizationRegistry","role",List.of("a:"+actor)).get(0)).longValue();
    if(org==0||(role!=1&&role!=2))throw new Blockchain.Rejected("Publisher authority required for identity");
    return request("Apply",List.of(Json.write(Map.of("method",method,"args",args,"org",org))),actor,true);
  }

  private List<Object> legacyRead(String method,List<String> args) {
    RuntimeException last=null;
    for(int attempt=0;attempt<3;attempt++) {
      try{return mirror.call("SoftwareIdentityRegistry",method,args);}
      catch(RuntimeException e){last=e;if(attempt<2)try{Thread.sleep(500);}catch(InterruptedException interrupted){Thread.currentThread().interrupt();throw new IllegalStateException(interrupted);}}
    }
    throw last;
  }

  @SuppressWarnings("unchecked")
  private void migrate(IdentityMapper identities) {
    var rows=identities.confirmedIdentities();
    if(rows.isEmpty())return;
    List<String> ids=rows.stream().map(x->Digests.sha256(x.get("id").toString())).toList();
    var existing=(Map<String,Object>)request("ReadMany",List.of(Json.write(ids)),"admin",false).get("result");
    List<Map<String,Object>> batch=new ArrayList<>();
    List<Object> receipts=new ArrayList<>();
    for(var row:rows) {
      String id=row.get("id").toString(), h=Digests.sha256(id);
      if(existing.containsKey(h))continue;
      var current=legacyRead("current",List.of("h:"+h));
      long revision=Long.parseLong(current.get(3).toString()), keyRevision=Long.parseLong(current.get(6).toString());
      String document=cn.trustledger.identity.application.IdentityService.hex(current.get(4));
      if(revision!=((Number)row.get("revision")).longValue()||!document.equals(row.get("document_hash"))
          ||Boolean.parseBoolean(current.get(2).toString())!="ACTIVE".equals(row.get("state"))||!artifacts.valid(document))
        throw new IllegalStateException("Cannot migrate mismatched legacy identity "+id);
      Map<String,String> documents=new TreeMap<>(),keys=new TreeMap<>();
      for(long n=1;n<=revision;n++) {
        String digest=cn.trustledger.identity.application.IdentityService.hex(legacyRead("documents",List.of("h:"+h,"i:"+n)).get(0));
        if(!artifacts.valid(digest))throw new IllegalStateException("Legacy document missing "+id);
        documents.put(Long.toString(n),digest);
      }
      for(long n=1;n<=keyRevision;n++)keys.put(Long.toString(n),legacyRead("keys",List.of("h:"+h,"i:"+n)).get(0).toString().toLowerCase(Locale.ROOT));
      Map<String,Object> record=new LinkedHashMap<>();
      record.put("controller",current.get(0).toString().toLowerCase(Locale.ROOT));record.put("org",current.get(1));record.put("active",current.get(2));
      record.put("revision",revision);record.put("document",document);record.put("key",current.get(5).toString().toLowerCase(Locale.ROOT));record.put("keyRevision",keyRevision);
      record.put("documents",documents);record.put("keys",keys);record.put("legacy",true);
      batch.add(Map.of("id",h,"record",record));
      if(batch.size()==40){receipts.add(request("Import",List.of(Json.write(batch)),"admin",true));batch.clear();}
    }
    if(!batch.isEmpty())receipts.add(request("Import",List.of(Json.write(batch)),"admin",true));
    if(!receipts.isEmpty())try{Files.writeString(paths.runtime.resolve("fabric/migration-"+System.currentTimeMillis()+".json"),Json.write(Map.of("source","verified legacy FISCO state and documents","receipts",receipts)));}catch(Exception e){throw new IllegalStateException(e);}
  }
}

package cn.trustledger.platform.adapter.chain;

import cn.trustledger.platform.adapter.crypto.LocalKeyVault;
import cn.trustledger.platform.port.Blockchain;
import java.math.BigInteger;
import java.net.*;
import java.util.*;
import org.springframework.context.annotation.Primary;
import org.springframework.stereotype.Component;

/** Fabric is authoritative; a FISCO mirror is an explicitly trusted, retryable relay. */
@Component @Primary
public class DualBlockchain implements Blockchain {
  private static final String IDENTITY="SoftwareIdentityRegistry";
  private final FiscoBlockchain fisco;
  private final FabricIdentityLedger fabric;
  private final LocalKeyVault keys;
  public DualBlockchain(FiscoBlockchain fisco,FabricIdentityLedger fabric,LocalKeyVault keys){this.fisco=fisco;this.fabric=fabric;this.keys=keys;}
  private static String hex(Object x){return cn.trustledger.identity.application.IdentityService.hex(x);}

  @SuppressWarnings("unchecked")
  public List<Object> call(String contract,String method,List<String> args){
    if(!IDENTITY.equals(contract)||!Set.of("current","documents","keys").contains(method))return fisco.call(contract,method,args);
    var r=fabric.read(args.get(0).substring(2));
    var mirror=fisco.call(contract,method,args);
    if(r==null){
      if(method.equals("current")&&new BigInteger(mirror.get(3).toString()).signum()==0)return mirror;
      throw new IllegalStateException("Identity has not been confirmed on Fabric");
    }
    if(method.equals("current")){
      List<Object> result=List.of(r.get("controller"),new BigInteger(r.get("org").toString()),r.get("active"),new BigInteger(r.get("revision").toString()),r.get("document"),r.get("key"),new BigInteger(r.get("keyRevision").toString()));
      for(int i=0;i<result.size();i++){
        String a=i==4?hex(mirror.get(i)):mirror.get(i).toString();
        if(!a.equalsIgnoreCase(result.get(i).toString()))throw new IllegalStateException("Fabric identity and FISCO mirror are not synchronized");
      }
      return result;
    }
    String field=method.equals("documents")?"documents":"keys";
    var values=(Map<String,Object>)r.get(field);
    String value=Objects.toString(values.get(args.get(1).substring(2)),"");
    String mirrored=method.equals("documents")?hex(mirror.get(0)):mirror.get(0).toString();
    if(!value.equalsIgnoreCase(mirrored))throw new IllegalStateException("Historical identity mirror mismatch");
    return List.of(value);
  }

  public Receipt send(String contract,String method,String key,List<String> args){
    if(!IDENTITY.equals(contract)){
      if(contract.equals("ScanEvidenceRegistry")&&method.equals("record"))
        requireActive(args.get(2));
      if(contract.equals("SoftwareReleaseRegistry")&&method.equals("publish"))
        requireActive(args.get(1));
      return fisco.send(contract,method,key,args);
    }
    String actor=keys.describe(key).address();
    String op=args.get(0).substring(2);
    if(!fabric.applied(op,actor,method,args.subList(1,args.size()))) {
      call(IDENTITY,"current",List.of(args.get(1)));
      fabric.apply(method,actor,args);
    }
    // After Fabric commits, a failed mirror is pending synchronization, never a failed identity.
    try {
      var prior=fisco.applied(contract,op,actor,method,args.subList(1,args.size()));
      return prior!=null?prior:fisco.send(contract,method,key,args);
    }catch(Rejected e){throw new IllegalStateException("Fabric committed; FISCO relay requires reconciliation",e);}
  }

  private void requireActive(String software){
    var current=call(IDENTITY,"current",List.of(software));
    if(!Boolean.parseBoolean(current.get(2).toString()))throw new Rejected("Identity deactivated");
  }

  public Receipt applied(String contract,String op,String expectedActor,String method,List<String> args){
    if(IDENTITY.equals(contract)){
      String actor=expectedActor.isEmpty()?keys.describe(rootKey()).address():expectedActor;
      if(!fabric.applied(op,actor,method,args))return null;
    }
    return fisco.applied(contract,op,expectedActor,method,args);
  }

  public Map<String,Object> status(){
    var result=new LinkedHashMap<>(fisco.status());
    Map<String,Object> state;
    try{state=new LinkedHashMap<>(fabric.status());}catch(Exception e){state=new LinkedHashMap<>(Map.of("connected",false,"message","Fabric identity ledger unavailable"));}
    List<Object> nodes=new ArrayList<>();
    for(int i=0;i<5;i++){
      boolean reachable;
      try(Socket s=new Socket()){s.connect(new InetSocketAddress("127.0.0.1",27050+i),200);reachable=true;}catch(Exception e){reachable=false;}
      nodes.add(Map.of("name","orderer"+i,"port",27050+i,"reachable",reachable));
    }
    state.put("orderers",nodes);state.put("role","软件身份权威账本");state.put("consensus","Raft");
    state.put("endorsement","Org1 AND Org2");
    result.put("fabric",state);result.put("fiscoConnected",result.get("connected"));
    result.put("connected",Boolean.TRUE.equals(result.get("connected"))&&Boolean.TRUE.equals(state.get("connected")));
    result.put("engine","Fabric 3.1.5 + FISCO BCOS 3.16.4");
    result.put("topology","Fabric：5个排序节点、2个组织各1个记账节点；FISCO：5个PBFT共识节点。均在本机。");
    return result;
  }
  public String network(){return fisco.network();}
  public String identityNetwork(){return fabric.network();}
  public Map<String,Object> identityEvidence(String id){
    var r=fabric.read(cn.trustledger.platform.domain.Digests.sha256(id));
    if(r==null)return Map.of("state","PENDING");
    return Map.of("authority","Hyperledger Fabric","channel","identity","network",fabric.network(),
        "transactionId",Objects.toString(r.get("lastTransactionId"),""),"importedFromFisco",Boolean.TRUE.equals(r.get("legacy")));
  }
  public String address(String c){return fisco.address(c);}
  public String rootKey(){return fisco.rootKey();}
  public long height(){return fisco.height();}
  public List<Event> events(long n){return fisco.events(n);}
}

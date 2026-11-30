package cn.trustledger;

import cn.trustledger.platform.adapter.chain.*;
import cn.trustledger.platform.adapter.crypto.LocalKeyVault;
import cn.trustledger.platform.port.*;
import java.math.BigInteger;
import java.util.*;
import org.junit.jupiter.api.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class DualBlockchainTest {
  final String registry="SoftwareIdentityRegistry", actor="0x"+"a".repeat(40),op="b".repeat(64), id="c".repeat(64),doc="d".repeat(64);
  FiscoBlockchain mirror; FabricIdentityLedger fabric; LocalKeyVault keys; DualBlockchain chain;
  List<String> args;
  @BeforeEach void setup(){
    mirror=mock(FiscoBlockchain.class);fabric=mock(FabricIdentityLedger.class);keys=mock(LocalKeyVault.class);
    chain=new DualBlockchain(mirror,fabric,keys);
    when(fabric.read(id)).thenReturn(null);
    args=List.of("h:"+op,"h:"+id,"h:"+doc,"a:"+actor);
    when(keys.describe("owner-key")).thenReturn(new KeyVault.Key("owner-key",actor,"public"));
    when(mirror.call(registry,"current",List.of("h:"+id))).thenReturn(List.of(actor,BigInteger.ONE,true,BigInteger.ZERO,doc,actor,BigInteger.ONE));
  }
  @Test void fabricMustCommitBeforeMirrorWrite(){
    chain.send(registry,"create","owner-key",args);
    var order=inOrder(fabric,mirror);
    order.verify(fabric).apply("create",actor,args);
    order.verify(mirror).send(registry,"create","owner-key",args);
  }
  @Test void fabricFailureCannotWriteMirror(){
    when(fabric.apply("create",actor,args)).thenThrow(new IllegalStateException("offline"));
    assertThrows(IllegalStateException.class,()->chain.send(registry,"create","owner-key",args));
    verify(mirror,never()).send(anyString(),anyString(),anyString(),anyList());
  }
  @Test void retryAfterPartialCommitDoesNotRepeatFabricMutation(){
    when(fabric.applied(op,actor,"create",args.subList(1,args.size()))).thenReturn(true);
    when(mirror.send(registry,"create","owner-key",args)).thenThrow(new Blockchain.Rejected("temporary mirror conflict"));
    assertThrows(IllegalStateException.class,()->chain.send(registry,"create","owner-key",args));
    verify(fabric,never()).apply(anyString(),anyString(),anyList());
    var receipt=new Blockchain.Receipt("fisco-transaction",12);
    when(mirror.applied(registry,op,actor,"create",args.subList(1,args.size()))).thenReturn(receipt);
    assertEquals(receipt,chain.send(registry,"create","owner-key",args));
    verify(mirror,times(1)).send(anyString(),anyString(),anyString(),anyList());
  }
  @Test void mirrorReceiptAloneCannotConfirmIdentity(){
    assertNull(chain.applied(registry,op,actor,"create",args.subList(1,args.size())));
    verify(mirror,never()).applied(anyString(),anyString(),anyString(),anyString(),anyList());
  }
  @Test void disagreementRejectsReadAndPublication(){
    when(fabric.read(id)).thenReturn(Map.of("controller",actor,"org",1,"active",true,"revision",2,"document",doc,"key",actor,"keyRevision",1));
    assertThrows(IllegalStateException.class,()->chain.call(registry,"current",List.of("h:"+id)));
    assertThrows(IllegalStateException.class,()->chain.send("SoftwareReleaseRegistry","publish","owner-key",args));
    verify(mirror,never()).send(anyString(),anyString(),anyString(),anyList());
  }
  @Test void fabricUnavailableBlocksEvidenceWrite(){
    when(fabric.read(id)).thenThrow(new IllegalStateException("offline"));
    assertThrows(IllegalStateException.class,()->chain.send("ScanEvidenceRegistry","record","owner-key",List.of("h:"+op,"h:run","h:"+id)));
    verify(mirror,never()).send(anyString(),anyString(),anyString(),anyList());
  }
}

package cn.trustledger;
import java.nio.file.Path;
import org.fisco.bcos.sdk.v3.BcosSDK;
/** Old native transport, isolated read-only reproducer; not used by the application. */
public class FiscoNativeBaseline {
  public static void main(String[] args) throws Exception {
    var sdk=BcosSDK.build(Path.of(args[0],"runtime/sdk.toml").toString());
    var client=sdk.getClient("group0");
    long end=System.nanoTime()+Long.parseLong(args[1])*1_000_000_000L,count=0;
    try {
      while(System.nanoTime()<end) { client.getBlockNumber();count++;Thread.sleep(10); }
      System.out.println("Native probe completed without reproducing crash; reads="+count);
    } finally { sdk.stopAll(); }
  }
}

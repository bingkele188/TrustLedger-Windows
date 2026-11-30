package cn.trustledger;

import static org.junit.jupiter.api.Assertions.*;
import cn.trustledger.platform.adapter.chain.FiscoRpc;
import cn.trustledger.platform.application.Json;
import com.sun.net.httpserver.*;
import java.net.*;
import java.nio.file.*;
import java.security.*;
import java.security.cert.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import javax.net.ssl.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.io.TempDir;

class FiscoRpcTest {
  @TempDir static Path temp;
  static Path good, foreign;
  static SSLContext serverContext;
  static String fingerprint;
  HttpsServer server;
  ExecutorService executor;
  AtomicInteger requests = new AtomicInteger();
  Set<String> tlsSessions = ConcurrentHashMap.newKeySet();
  String mode = "ok";

  @BeforeAll static void certificates() throws Exception {
    good = generate("good"); foreign = generate("foreign");
    var keys = KeyStore.getInstance("PKCS12");
    try (var in = Files.newInputStream(good.resolve("server.p12"))) { keys.load(in, "changeit".toCharArray()); }
    var km = KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm());
    km.init(keys, "changeit".toCharArray());
    var trusts = KeyStore.getInstance("PKCS12"); trusts.load(null, null);
    try (var in = Files.newInputStream(good.resolve("ca.crt"))) {
      trusts.setCertificateEntry("ca", CertificateFactory.getInstance("X.509").generateCertificate(in));
    }
    var tm = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm()); tm.init(trusts);
    serverContext = SSLContext.getInstance("TLS"); serverContext.init(km.getKeyManagers(), tm.getTrustManagers(), null);
    fingerprint = FiscoRpc.fingerprint(keys.getCertificate("server"));
  }

  static Path generate(String name) throws Exception {
    Path dir = temp.resolve(name); Files.createDirectories(dir);
    run(dir, "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1", "-subj", "/CN="+name,
        "-keyout", "ca.key", "-out", "ca.crt");
    for (String who : List.of("sdk", "server")) {
      run(dir, "req", "-new", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN="+who,
          "-keyout", who+".key", "-out", who+".csr");
      run(dir, "x509", "-req", "-in", who+".csr", "-CA", "ca.crt", "-CAkey", "ca.key",
          "-CAcreateserial", "-days", "1", "-out", who+".crt");
      run(dir, "pkcs8", "-topk8", "-nocrypt", "-in", who+".key", "-out", who+"-pkcs8.key");
      Files.move(dir.resolve(who+"-pkcs8.key"), dir.resolve(who+".key"), StandardCopyOption.REPLACE_EXISTING);
    }
    run(dir, "pkcs12", "-export", "-name", "server", "-inkey", "server.key", "-in", "server.crt",
        "-certfile", "ca.crt", "-out", "server.p12", "-passout", "pass:changeit");
    return dir;
  }

  static void run(Path cwd, String... args) throws Exception {
    var command = new ArrayList<String>(); command.add("openssl"); command.addAll(List.of(args));
    var process = new ProcessBuilder(command).directory(cwd.toFile()).redirectErrorStream(true).start();
    String output = new String(process.getInputStream().readAllBytes());
    assertEquals(0, process.waitFor(), output);
  }

  @BeforeEach void start() throws Exception {
    executor = Executors.newVirtualThreadPerTaskExecutor();
    server = HttpsServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
    server.setHttpsConfigurator(new HttpsConfigurator(serverContext) {
      public void configure(HttpsParameters parameters) {
        SSLParameters ssl = serverContext.getDefaultSSLParameters(); ssl.setNeedClientAuth(true);
        parameters.setSSLParameters(ssl);
      }
    });
    server.setExecutor(executor);
    server.createContext("/", exchange -> {
      tlsSessions.add(HexFormat.of().formatHex(((HttpsExchange)exchange).getSSLSession().getId()));
      requests.incrementAndGet();
      var input = Json.tree(new String(exchange.getRequestBody().readAllBytes()));
      if (mode.equals("drop")) { exchange.close(); return; }
      long id = input.path("id").longValue() + (mode.equals("badId") ? 1 : 0);
      Map<String,Object> body = new LinkedHashMap<>(Map.of("id", id, "jsonrpc", "2.0"));
      if (mode.equals("rpcError")) body.put("error", Map.of("code", -32602));
      else body.put("result", 123);
      byte[] response = Json.write(body).getBytes();
      exchange.sendResponseHeaders(200, response.length);
      exchange.getResponseBody().write(response); exchange.close();
    });
    server.start();
  }
  @AfterEach void stop() { server.stop(0); executor.shutdownNow(); }
  FiscoRpc.Endpoint endpoint() {
    return new FiscoRpc.Endpoint(URI.create("https://127.0.0.1:"+server.getAddress().getPort()+"/"), fingerprint);
  }
  @Test void authenticatedPinnedTlsSupportsConcurrentRequests() throws Exception {
    FiscoRpc rpc = new FiscoRpc(good, List.of(endpoint()));
    try (var pool = Executors.newFixedThreadPool(8)) {
      List<Future<Integer>> results = new ArrayList<>();
      for (int i=0; i<32; i++) results.add(pool.submit(() -> rpc.read("getBlockNumber", List.of("group0", "")).intValue()));
      for (var result:results) assertEquals(123, result.get());
    }
    assertEquals(32, requests.get());
    assertEquals(32, tlsSessions.size(), "Each RPC must fully authenticate instead of resuming a TLS session");
  }
  @Test void wrongNodeCertificateIsRejectedEvenWhenCaIsTrusted() throws Exception {
    FiscoRpc rpc = new FiscoRpc(good, List.of(new FiscoRpc.Endpoint(endpoint().uri(), "0".repeat(64))));
    assertThrows(IllegalStateException.class, () -> rpc.read("getBlockNumber", List.of()));
    assertEquals(0, requests.get());
  }
  @Test void untrustedCaAndClientCertificateAreRejected() throws Exception {
    FiscoRpc rpc = new FiscoRpc(foreign, List.of(endpoint()));
    assertThrows(IllegalStateException.class, () -> rpc.read("getBlockNumber", List.of()));
    assertEquals(0, requests.get());
  }
  @Test void mismatchedResponseIdFailsClosed() throws Exception {
    mode="badId"; FiscoRpc rpc = new FiscoRpc(good, List.of(endpoint()));
    assertThrows(IllegalStateException.class, () -> rpc.read("getBlockNumber", List.of()));
  }
  @Test void rpcErrorDoesNotBecomeSuccess() throws Exception {
    mode="rpcError"; FiscoRpc rpc = new FiscoRpc(good, List.of(endpoint()));
    assertThrows(IllegalStateException.class, () -> rpc.read("call", List.of()));
  }
  @Test void readFailsOverButAnUncertainWriteIsNotRepeated() throws Exception {
    int closedPort;
    try (var socket = new java.net.ServerSocket(0)) { closedPort=socket.getLocalPort(); }
    var unavailable = new FiscoRpc.Endpoint(URI.create("https://127.0.0.1:"+closedPort+"/"), fingerprint);
    var read = new FiscoRpc(good, List.of(unavailable,endpoint()));
    assertEquals(123,read.read("getBlockNumber",List.of()).intValue());
    var write = new FiscoRpc(good, List.of(unavailable,endpoint()));
    assertThrows(IllegalStateException.class, () -> write.submit("test-signed-tx"));
    assertEquals(1,requests.get());
  }
  @Test void lostWriteResponseIsNotResubmitted() throws Exception {
    mode="drop"; var rpc = new FiscoRpc(good,List.of(endpoint(),endpoint()));
    assertThrows(IllegalStateException.class, () -> rpc.submit("test-signed-tx"));
    assertEquals(1,requests.get());
  }
  @Test void arbitraryRemoteAndPlaintextEndpointsAreRejected() {
    for(String url:List.of("http://127.0.0.1:21200/","https://example.com/","https://u:p@127.0.0.1/"))
      assertThrows(IllegalArgumentException.class, () -> new FiscoRpc.Endpoint(URI.create(url),fingerprint));
  }
}

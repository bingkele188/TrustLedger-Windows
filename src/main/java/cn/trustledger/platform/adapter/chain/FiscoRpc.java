package cn.trustledger.platform.adapter.chain;

import cn.trustledger.platform.application.Json;
import com.fasterxml.jackson.databind.JsonNode;
import java.io.*;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.*;
import java.security.cert.CertificateFactory;
import java.security.cert.X509Certificate;
import java.security.spec.PKCS8EncodedKeySpec;
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import javax.net.ssl.*;

/** FISCO JSON-RPC over JDK TLS. Never creates the SDK's native WebSocket/TLS client. */
public final class FiscoRpc {
  private static final int MAX_RESPONSE = 8 * 1024 * 1024;
  private final KeyManager[] keyManagers;
  private final TrustManager[] trustManagers;
  private final SecureRandom random = new SecureRandom();
  private final List<Endpoint> endpoints;
  private final AtomicInteger preferred = new AtomicInteger();
  private final AtomicLong sequence = new AtomicLong();
  public record Endpoint(URI uri, String certificateSha256) {
    public Endpoint {
      if (!"https".equals(uri.getScheme()) || !"127.0.0.1".equals(uri.getHost())
          || uri.getUserInfo() != null || uri.getQuery() != null || uri.getFragment() != null)
        throw new IllegalArgumentException("FISCO端点须为固定的本机HTTPS地址");
      if (!certificateSha256.matches("[0-9a-f]{64}"))
        throw new IllegalArgumentException("节点证书摘要无效");
    }
  }

  public FiscoRpc(Path runtime) throws Exception {
    this(runtime.resolve("nodes/127.0.0.1/sdk"), localEndpoints(runtime));
  }

  // Also used by transport acceptance tests with an independently generated test CA.
  public FiscoRpc(Path clientCertificates, List<Endpoint> endpoints) throws Exception {
    if (endpoints.isEmpty()) throw new IllegalArgumentException("缺少FISCO端点");
    this.endpoints = List.copyOf(endpoints);
    var ca = certificate(clientCertificates.resolve("ca.crt"));
    var client = certificate(clientCertificates.resolve("sdk.crt"));
    ca.checkValidity(); client.checkValidity();
    String pem = Files.readString(clientCertificates.resolve("sdk.key"));
    if (!pem.startsWith("-----BEGIN PRIVATE KEY-----"))
      throw new IllegalArgumentException("SDK证书私钥需要PKCS8格式");
    byte[] der = Base64.getMimeDecoder().decode(pem.replace("-----BEGIN PRIVATE KEY-----", "")
        .replace("-----END PRIVATE KEY-----", ""));
    PrivateKey privateKey = KeyFactory.getInstance("RSA").generatePrivate(new PKCS8EncodedKeySpec(der));
    Arrays.fill(der, (byte) 0);
    KeyStore identity = KeyStore.getInstance("PKCS12"); identity.load(null, null);
    char[] password = new char[0];
    identity.setKeyEntry("sdk", privateKey, password, new java.security.cert.Certificate[]{client, ca});
    KeyManagerFactory km = KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm());
    km.init(identity, password);
    KeyStore trust = KeyStore.getInstance("PKCS12"); trust.load(null, null);
    trust.setCertificateEntry("fisco-ca", ca);
    TrustManagerFactory tm = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
    tm.init(trust);
    keyManagers=km.getKeyManagers(); trustManagers=tm.getTrustManagers();
  }

  private static X509Certificate certificate(Path file) throws Exception {
    try (InputStream in = Files.newInputStream(file)) {
      return (X509Certificate) CertificateFactory.getInstance("X.509").generateCertificate(in);
    }
  }

  private static List<Endpoint> localEndpoints(Path runtime) throws Exception {
    List<Endpoint> peers = new ArrayList<>();
    for (int i = 0; i < 5; i++)
      peers.add(new Endpoint(URI.create("https://127.0.0.1:" + (21200 + i) + "/"),
          fingerprint(certificate(runtime.resolve("nodes/127.0.0.1/node" + i + "/conf/ssl.crt")))));
    return peers;
  }

  public static String fingerprint(java.security.cert.Certificate cert) throws Exception {
    return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(cert.getEncoded()));
  }

  public JsonNode read(String method, List<?> parameters) {
    return request(method, parameters, true);
  }

  public JsonNode submit(String signedTransaction) {
    // Never repeat an uncertain write on a different node. ChainDispatcher reconciles operationId.
    return request("sendTransaction", List.of("group0", "", signedTransaction, false), false);
  }

  private JsonNode request(String method, List<?> parameters, boolean readOnly) {
    long id = sequence.incrementAndGet();
    byte[] body = Json.write(Map.of("jsonrpc", "2.0", "id", id, "method", method, "params", parameters))
        .getBytes(StandardCharsets.UTF_8);
    int start = preferred.get();
    IOException last = null;
    for (int offset = 0; offset < (readOnly ? endpoints.size() : 1); offset++) {
      int index = (start + offset) % endpoints.size();
      Endpoint endpoint = endpoints.get(index);
      HttpsURLConnection connection = null;
      try {
        connection = (HttpsURLConnection) endpoint.uri().toURL().openConnection();
        // FISCO 3.16.4 HTTP TLS rejects resumed client-auth sessions with
        // "session id context uninitialized". A fresh context per connection avoids
        // resumption without weakening mutual authentication or changing global JVM TLS.
        SSLContext context=SSLContext.getInstance("TLS");
        context.init(keyManagers,trustManagers,random);
        connection.setSSLSocketFactory(context.getSocketFactory());
        // Official node certificates have no localhost SAN. The PKIX-validated leaf must match
        // this exact node's locally provisioned certificate, not merely any certificate of its CA.
        connection.setHostnameVerifier((hostname, session) -> {
          try {
            return endpoint.uri().getHost().equals(hostname)
                && endpoint.certificateSha256().equals(fingerprint(session.getPeerCertificates()[0]));
          } catch (Exception e) { return false; }
        });
        connection.setConnectTimeout(1000);
        connection.setReadTimeout(8000);
        connection.setInstanceFollowRedirects(false);
        connection.setRequestMethod("POST");
        connection.setRequestProperty("Content-Type", "application/json");
        connection.setDoOutput(true);
        connection.setFixedLengthStreamingMode(body.length);
        // Check the leaf even if HTTPS happened to accept a future certificate with matching SAN.
        connection.connect();
        if (!endpoint.certificateSha256().equals(fingerprint(connection.getServerCertificates()[0])))
          throw new SSLHandshakeException("FISCO节点证书与固定证书不符");
        try (OutputStream out = connection.getOutputStream()) { out.write(body); }
        if (connection.getResponseCode() != 200) throw new IOException("FISCO HTTP状态非200");
        byte[] response;
        try (InputStream in = connection.getInputStream()) { response = in.readNBytes(MAX_RESPONSE + 1); }
        if (response.length > MAX_RESPONSE) throw new IOException("FISCO响应过大");
        JsonNode envelope = Json.tree(new String(response, StandardCharsets.UTF_8));
        if (!envelope.path("jsonrpc").asText().equals("2.0") || !envelope.path("id").isIntegralNumber()
            || envelope.path("id").longValue() != id) throw new IOException("FISCO响应编号不匹配");
        if (envelope.has("error")) throw new IllegalStateException("FISCO RPC拒绝: " + envelope.path("error").path("code"));
        if (!envelope.has("result")) throw new IOException("FISCO响应缺少结果");
        preferred.set(index);
        return envelope.get("result");
      } catch (IOException e) { last = e; }
      catch (Exception e) { throw new IllegalStateException("FISCO响应校验失败", e); }
      finally { if (connection != null) connection.disconnect(); }
    }
    throw new IllegalStateException(readOnly ? "FISCO读取不可用" : "FISCO交易结果未知，需要核查原操作", last);
  }
}

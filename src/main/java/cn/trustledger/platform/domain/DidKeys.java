package cn.trustledger.platform.domain;

import com.fasterxml.jackson.databind.JsonNode;
import java.util.*;

/** Standard JWK public coordinates; legacy raw X||Y keys remain readable for old evidence. */
public final class DidKeys {
  private DidKeys() {}
  public static Map<String,String> jwk(String rawHex) {
    String hex=rawHex.replaceFirst("^0x", "");
    if(hex.length()==130&&hex.startsWith("04"))hex=hex.substring(2);
    if(!hex.matches("[0-9a-fA-F]{128}"))throw new IllegalArgumentException("secp256k1公钥格式无效");
    byte[] bytes=HexFormat.of().parseHex(hex);
    var b64=Base64.getUrlEncoder().withoutPadding();
    return Map.of("kty","EC","crv","secp256k1","x",b64.encodeToString(Arrays.copyOfRange(bytes,0,32)),
        "y",b64.encodeToString(Arrays.copyOfRange(bytes,32,64)));
  }
  public static String rawHex(JsonNode verificationMethod) {
    if(verificationMethod.has("publicKeyJwk")) {
      var key=verificationMethod.path("publicKeyJwk");
      if(!key.path("kty").asText().equals("EC")||!key.path("crv").asText().equals("secp256k1")||key.has("d"))
        throw new IllegalArgumentException("DID公钥类型无效");
      byte[] x=Base64.getUrlDecoder().decode(key.path("x").asText()),y=Base64.getUrlDecoder().decode(key.path("y").asText());
      if(x.length!=32||y.length!=32)throw new IllegalArgumentException("DID公钥坐标长度无效");
      return HexFormat.of().formatHex(x)+HexFormat.of().formatHex(y);
    }
    String hex=verificationMethod.path("publicKeyHex").asText().replaceFirst("^0x", "");
    if(hex.length()==130&&hex.startsWith("04"))hex=hex.substring(2);
    if(!hex.matches("[0-9a-fA-F]{128}"))throw new IllegalArgumentException("历史DID公钥格式无效");
    return hex.toLowerCase(Locale.ROOT);
  }
}

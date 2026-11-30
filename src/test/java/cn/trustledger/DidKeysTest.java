package cn.trustledger;
import static org.junit.jupiter.api.Assertions.*;
import cn.trustledger.platform.domain.DidKeys;
import cn.trustledger.platform.application.Json;
import java.util.*;
import org.junit.jupiter.api.Test;

class DidKeysTest {
  // Public secp256k1 generator point, not a secret test credential.
  final String key="79be667ef9dcbbac55a06295ce870b07029bfcdb2dce28d959f2815b16f81798"+
      "483ada7726a3c4655da4fbfc0e1108a8fd17b448a68554199c47d08ffb10d4b8";
  @Test void standardJwkRoundTripsWithoutPrivateMaterial() {
    var jwk=DidKeys.jwk(key);
    assertEquals(Set.of("kty","crv","x","y"),jwk.keySet());
    assertEquals("EC",jwk.get("kty"));assertEquals("secp256k1",jwk.get("crv"));
    assertEquals(32,Base64.getUrlDecoder().decode(jwk.get("x")).length);
    assertEquals(key,DidKeys.rawHex(Json.tree(Json.write(Map.of("publicKeyJwk",jwk)))));
  }
  @Test void legacyRawAndSec1KeysRemainReadable() {
    for(String h:List.of(key,"04"+key,"0x04"+key))
      assertEquals(key,DidKeys.rawHex(Json.tree(Json.write(Map.of("publicKeyHex",h)))));
  }
  @Test void wrongCurvePrivateMaterialAndCoordinateSizeAreRejected() {
    for(String field:List.of("crv","d","x")) {
      var jwk=new HashMap<>(DidKeys.jwk(key));jwk.put(field,field.equals("crv")?"P-256":"AA");
      assertThrows(IllegalArgumentException.class,()->DidKeys.rawHex(Json.tree(Json.write(Map.of("publicKeyJwk",jwk)))));
    }
  }
  @Test void malformedHexCannotBecomeAJwk() {
    for(String h:List.of("ab","0".repeat(129),"z".repeat(128))) assertThrows(IllegalArgumentException.class,()->DidKeys.jwk(h));
  }
}

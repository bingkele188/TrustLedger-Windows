package cn.trustledger;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import cn.trustledger.platform.adapter.crypto.LocalKeyVault;
import cn.trustledger.platform.adapter.files.ContentAddressedArtifacts;
import cn.trustledger.platform.adapter.persistence.*;
import cn.trustledger.platform.application.PathsConfig;
import cn.trustledger.platform.domain.*;
import java.nio.file.*;
import java.util.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.io.TempDir;

class SecurityAndStorageTest {
  @TempDir Path folder;
  LocalKeyVault vault;
  Map<String, Map<String, Object>> db;
  PathsConfig paths;

  @BeforeEach
  void setup() throws Exception {
    paths = new PathsConfig(folder.toString());
    db = new HashMap<>();
    KeyMapper rows = mock(KeyMapper.class);
    doAnswer(
            i -> {
              db.put(
                  i.getArgument(0),
                  Map.of(
                      "address",
                      i.getArgument(1),
                      "public_hex",
                      i.getArgument(2),
                      "ciphertext",
                      i.getArgument(3)));
              return null;
            })
        .when(rows)
        .insert(anyString(), anyString(), anyString(), anyString());
    when(rows.get(anyString())).thenAnswer(i -> db.get(i.getArgument(0)));
    vault = new LocalKeyVault(rows, paths);
  }

  @Test
  void canonicalContractSignatureVerifiesLocally() {
    var k = vault.create();
    String digest = Digests.sha256("approved manifest");
    String signature = vault.sign(k.id(), digest);
    assertEquals(130, signature.length());
    assertTrue(vault.verify(k.publicHex(), digest, signature));
  }

  @Test
  void changedMessageAndWrongKeyRejected() {
    var k = vault.create();
    var other = vault.create();
    String digest = Digests.sha256("manifest");
    String signature = vault.sign(k.id(), digest);
    assertFalse(vault.verify(k.publicHex(), Digests.sha256("changed manifest"), signature));
    assertFalse(vault.verify(other.publicHex(), digest, signature));
  }

  @Test
  void damagedSignatureRejected() {
    var k = vault.create();
    String d = Digests.sha256("x"), s = vault.sign(k.id(), d);
    assertFalse(vault.verify(k.publicHex(), d, "00".repeat(65)));
    assertFalse(vault.verify(k.publicHex(), d, s.substring(0, 128) + "09"));
    assertFalse(vault.verify(k.publicHex(), d, s.substring(0, 100)));
  }

  @Test
  void missingMasterCannotSilentlyReplaceExistingCustody() throws Exception {
    KeyMapper rows = mock(KeyMapper.class);
    when(rows.count()).thenReturn(1L);
    Files.delete(paths.runtime.resolve("master.key"));
    assertThrows(IllegalStateException.class, () -> new LocalKeyVault(rows, paths));
    assertFalse(Files.exists(paths.runtime.resolve("master.key")));
  }

  @Test
  void damagedCiphertextCannotLoadPrivateKey() {
    var k = vault.create();
    var r = new HashMap<>(db.get(k.id()));
    String value = r.get("ciphertext").toString();
    r.put("ciphertext", value.substring(0, value.length() - 4) + "AAAA");
    db.put(k.id(), r);
    assertThrows(IllegalStateException.class, () -> vault.load(k.id()));
  }

  @Test
  void contentAddressedReadRejectsModifiedAndMissingBytes() throws Exception {
    var a = new ContentAddressedArtifacts(paths, mock(ArtifactMapper.class));
    byte[] b = "immutable evidence".getBytes();
    String h = a.put(b, "text/plain");
    assertEquals(h, a.put(b, "text/plain"));
    assertArrayEquals(b, a.read(h));
    Path file = paths.runtime.resolve("objects").resolve(h.substring(0, 2)).resolve(h);
    Files.writeString(file, "tampered");
    assertFalse(a.valid(h));
    assertThrows(Problem.class, () -> a.read(h));
    assertThrows(Problem.class, () -> a.put(b, "text/plain"));
    Files.delete(file);
    assertThrows(Problem.class, () -> a.read(h));
  }

  @Test
  void artifactPathsCannotEscapeStore() throws Exception {
    var a = new ContentAddressedArtifacts(paths, mock(ArtifactMapper.class));
    assertThrows(Problem.class, () -> a.read("../../master.key"));
  }
}

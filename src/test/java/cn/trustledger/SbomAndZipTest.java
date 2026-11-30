package cn.trustledger;

import static org.junit.jupiter.api.Assertions.*;

import cn.trustledger.platform.application.Json;
import cn.trustledger.platform.domain.Problem;
import cn.trustledger.sbom.domain.SbomNormalizer;
import cn.trustledger.scan.adapter.tools.SafeZip;
import java.io.*;
import java.nio.*;
import java.nio.file.*;
import java.util.*;
import java.util.zip.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.io.TempDir;

class SbomAndZipTest {
  @TempDir Path folder;

  byte[] zip(String name) throws Exception {
    var out = new ByteArrayOutputStream();
    try (var z = new ZipOutputStream(out)) {
      z.putNextEntry(new ZipEntry(name));
      z.write("content".getBytes());
      z.closeEntry();
    }
    return out.toByteArray();
  }

  @Test
  void normalZipExtractsButTraversalAndAbsolutePathsFail() throws Exception {
    SafeZip.extract(zip("app/package-lock.json"), folder.resolve("safe"));
    assertTrue(Files.exists(folder.resolve("safe/app/package-lock.json")));
    for (String path : List.of("../outside", "/absolute", "C:/windows", "x\\evil"))
      assertThrows(
          IllegalArgumentException.class,
          () -> SafeZip.extract(zip(path), folder.resolve(UUID.randomUUID().toString())));
    assertFalse(Files.exists(folder.resolve("outside")));
  }

  @Test
  void encryptedAndSymlinkEntriesRejectedBeforeWriting() throws Exception {
    byte[] bytes = zip("entry");
    ByteBuffer b = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN);
    int central = -1;
    for (int i = 0; i < bytes.length - 4; i++)
      if (b.getInt(i) == 0x02014b50) {
        central = i;
        break;
      }
    assertTrue(central > 0);
    b.putShort(central + 8, (short) 1);
    assertThrows(
        IllegalArgumentException.class, () -> SafeZip.extract(bytes, folder.resolve("encrypted")));
    b.putShort(central + 8, (short) 0);
    b.putInt(central + 38, 0120000 << 16);
    assertThrows(
        IllegalArgumentException.class, () -> SafeZip.extract(bytes, folder.resolve("symlink")));
  }

  @Test
  void truncatedZipRejected() throws Exception {
    byte[] b = zip("f");
    assertThrows(
        IllegalArgumentException.class,
        () -> SafeZip.extract(Arrays.copyOf(b, b.length - 3), folder));
  }

  @Test
  void repeatedPackageNameDoesNotMergeDistinctDocumentRefs() {
    var d =
        Json.tree(
            "{\"bomFormat\":\"CycloneDX\",\"components\":[{\"bom-ref\":\"a\",\"name\":\"same\",\"version\":\"1\",\"purl\":\"pkg:npm/same@1\"},{\"bom-ref\":\"b\",\"name\":\"same\",\"version\":\"2\",\"purl\":\"pkg:npm/same@2\"}],\"dependencies\":[{\"ref\":\"a\",\"dependsOn\":[\"b\"]}]}");
    var inventory = new SbomNormalizer().cyclonedx(d);
    assertEquals(2, inventory.components().size());
    assertEquals("a", inventory.dependencies().get(0).get("from"));
    assertEquals("b", inventory.dependencies().get(0).get("to"));
    assertEquals(false, inventory.dependencies().get(0).get("heuristic"));
  }

  @Test
  void absentRelationsAreNotInvented() {
    var d =
        Json.tree(
            "{\"bomFormat\":\"CycloneDX\",\"components\":[{\"bom-ref\":\"a\",\"name\":\"one\"},{\"bom-ref\":\"b\",\"name\":\"two\"}]}");
    assertTrue(new SbomNormalizer().cyclonedx(d).dependencies().isEmpty());
  }

  @Test
  void repeatedOrMissingRefRejected() {
    var d =
        Json.tree(
            "{\"bomFormat\":\"CycloneDX\",\"components\":[{\"bom-ref\":\"a\",\"name\":\"one\"},{\"bom-ref\":\"a\",\"name\":\"two\"}]}");
    assertThrows(Problem.class, () -> new SbomNormalizer().cyclonedx(d));
  }
}

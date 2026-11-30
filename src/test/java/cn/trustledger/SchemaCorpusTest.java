package cn.trustledger;

import static org.junit.jupiter.api.Assertions.*;

import cn.trustledger.platform.application.Json;
import cn.trustledger.sbom.adapter.schema.OfficialSchemaValidation;
import java.nio.file.*;
import java.util.*;
import org.junit.jupiter.api.*;

@Tag("benchmark")
class SchemaCorpusTest {
  @Test
  void validateAllSixtyBenchmarkPairs() throws Exception {
    Path root = Path.of(System.getProperty("trustledger.root", "."));
    Path corpus = root.resolve("runtime/benchmark");
    var validator = new OfficialSchemaValidation();
    List<Map<String, Object>> results = new ArrayList<>();
    try (var stream = Files.list(corpus)) {
      for (Path folder :
          stream
              .filter(p -> p.getFileName().toString().matches("(node|java)-[0-9]+-run-[0-9]+"))
              .sorted()
              .toList()) {
        long start = System.nanoTime();
        validator.validate(Files.readAllBytes(folder.resolve("spdx.json")));
        validator.validate(Files.readAllBytes(folder.resolve("cyclonedx.json")));
        results.add(
            Map.of(
                "sample",
                folder.getFileName().toString(),
                "seconds",
                (System.nanoTime() - start) / 1e9,
                "documents",
                2,
                "result",
                "PASS"));
      }
    }
    assertEquals(60, results.size());
    Files.writeString(
        root.resolve("docs/evidence/schema-corpus.json"),
        Json.write(Map.of("pairs", 60, "documents", 120, "cases", results)));
  }
}

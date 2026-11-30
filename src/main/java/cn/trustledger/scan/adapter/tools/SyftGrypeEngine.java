package cn.trustledger.scan.adapter.tools;

import cn.trustledger.platform.application.*;
import cn.trustledger.platform.port.JobHandler;
import cn.trustledger.scan.port.AnalysisEngine;
import java.nio.file.*;
import java.util.*;
import org.springframework.stereotype.Component;

@Component
public class SyftGrypeEngine implements AnalysisEngine {
  private final PathsConfig paths;
  private final Processes process;

  public SyftGrypeEngine(PathsConfig p, Processes r) {
    paths = p;
    process = r;
  }

  public Product analyze(
      String id, Map<String, Object> version, byte[] input, Path database, Runnable check)
      throws Exception {
    Path folder = paths.runtime.resolve("work").resolve(id).resolve(UUID.randomUUID().toString()),
        source = folder.resolve("source");
    Files.createDirectories(source);
    Map<String, String> env =
        Map.of(
            "GRYPE_DB_CACHE_DIR",
            database.toString(),
            "GRYPE_DB_AUTO_UPDATE",
            "false",
            "GRYPE_CHECK_FOR_APP_UPDATE",
            "false",
            "SYFT_CHECK_FOR_APP_UPDATE",
            "false");
    String target;
    if ("ZIP".equals(version.get("input_kind"))) {
      try {
        SafeZip.extract(input, source);
      } catch (IllegalArgumentException e) {
        throw new JobHandler.PermanentFailure(e.getMessage());
      }
      target = "dir:.";
    } else {
      Path original = folder.resolve("original-sbom.json");
      Files.write(original, input);
      target = original.toString();
    }
    long start = System.nanoTime();
    List<String> syft = new ArrayList<>(List.of(paths.root.resolve("tools/bin/syft").toString()));
    if ("SBOM".equals(version.get("input_kind"))) syft.add("convert");
    syft.addAll(
        List.of(
            target,
            "-q",
            "-o",
            "spdx-json=" + folder.resolve("spdx.json"),
            "-o",
            "cyclonedx-json=" + folder.resolve("cyclonedx.json"),
            "-o",
            "syft-json=" + folder.resolve("syft.json")));
    process.run(syft, source, folder.resolve("syft.log"), env, 120);
    long sbomMillis = (System.nanoTime() - start) / 1000000;
    check.run();
    start = System.nanoTime();
    process.run(
        List.of(
            paths.root.resolve("tools/bin/grype").toString(),
            "sbom:" + folder.resolve("syft.json"),
            "-q",
            "-o",
            "json",
            "--file",
            folder.resolve("report.json").toString()),
        source,
        folder.resolve("grype.log"),
        env,
        300);
    long scanMillis = (System.nanoTime() - start) / 1000000;
    check.run();
    var syftDoc = Json.tree(Files.readString(folder.resolve("syft.json")));
    var report = Json.tree(Files.readString(folder.resolve("report.json")));
    if (syftDoc.path("artifacts").isEmpty())
      throw new JobHandler.PermanentFailure("未识别到组件；请提供包含锁文件或JAR的软件包，不能据此判定安全");
    return new Product(
        Files.readAllBytes(folder.resolve("spdx.json")),
        Files.readAllBytes(folder.resolve("cyclonedx.json")),
        Files.readAllBytes(folder.resolve("report.json")),
        Map.of(
            "sbomMillis",
            sbomMillis,
            "scanMillis",
            scanMillis,
            "syftVersion",
            syftDoc.path("descriptor").path("version").asText(),
            "grypeVersion",
            report.path("descriptor").path("version").asText(),
            "collector",
            "Syft/Grype",
            "parserVersion",
            "trustledger-cdx-1",
            "dependencyPolicy",
            "Only declared document references; no inferred edges"));
  }
}

package cn.trustledger.scan.port;

import java.nio.file.Path;
import java.util.Map;

public interface AnalysisEngine {
  record Product(byte[] spdx, byte[] cyclonedx, byte[] report, Map<String, Object> summary) {}

  Product analyze(
      String runId, Map<String, Object> version, byte[] input, Path database, Runnable check)
      throws Exception;
}

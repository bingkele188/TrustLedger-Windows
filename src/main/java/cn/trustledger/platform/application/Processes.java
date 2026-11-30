package cn.trustledger.platform.application;

import cn.trustledger.platform.port.JobHandler;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import org.springframework.stereotype.Component;

@Component
public class Processes {
  public void run(List<String> command, Path work, Path log, Map<String, String> env, int seconds)
      throws Exception {
    Files.createDirectories(log.getParent());
    ProcessBuilder b =
        new ProcessBuilder(command)
            .directory(work.toFile())
            .redirectErrorStream(true)
            .redirectOutput(log.toFile());
    b.environment().keySet().removeIf(k -> k.startsWith("TRUSTLEDGER_"));
    b.environment().putAll(env);
    Process p = b.start();
    try {
      if (!p.waitFor(seconds, TimeUnit.SECONDS)) {
        p.destroyForcibly();
        p.waitFor();
        throw new IllegalStateException("外部分析超时");
      }
      if (p.exitValue() != 0)
        throw new JobHandler.PermanentFailure("工具执行失败（退出码" + p.exitValue() + "），请检查任务日志");
    } catch (InterruptedException e) {
      p.destroyForcibly();
      Thread.currentThread().interrupt();
      throw e;
    }
  }

  public static String hashFile(Path p) throws Exception {
    var d = java.security.MessageDigest.getInstance("SHA-256");
    try (var in = new java.security.DigestInputStream(Files.newInputStream(p), d)) {
      in.transferTo(java.io.OutputStream.nullOutputStream());
    }
    return HexFormat.of().formatHex(d.digest());
  }
}

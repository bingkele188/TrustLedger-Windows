package cn.trustledger.platform.application;

import java.nio.file.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class PathsConfig {
  public final Path root, runtime;

  public PathsConfig(@Value("${trustledger.root}") String root) throws Exception {
    this.root = Path.of(root).toAbsolutePath().normalize();
    runtime = this.root.resolve("runtime");
    Files.createDirectories(runtime);
  }
}

package cn.trustledger.platform.adapter.files;

import cn.trustledger.platform.adapter.persistence.ArtifactMapper;
import cn.trustledger.platform.application.PathsConfig;
import cn.trustledger.platform.domain.*;
import cn.trustledger.platform.port.Artifacts;
import java.nio.file.*;
import java.util.*;
import org.springframework.stereotype.Component;

@Component
public class ContentAddressedArtifacts implements Artifacts {
  private final Path root;
  private final ArtifactMapper rows;

  public ContentAddressedArtifacts(PathsConfig p, ArtifactMapper r) throws Exception {
    root = p.runtime.resolve("objects");
    Files.createDirectories(root);
    rows = r;
  }

  private Path path(String h) {
    Problem.require(h != null && h.matches("[a-f0-9]{64}"), 400, "文件摘要无效");
    return root.resolve(h.substring(0, 2)).resolve(h);
  }

  public String put(byte[] data, String type) {
    String h = Digests.sha256(data);
    Path dest = path(h);
    try {
      Files.createDirectories(dest.getParent());
      if (Files.exists(dest)) {
        Problem.require(valid(h), 409, "已有证据文件校验失败，已停止写入");
      } else {
        Path temp = Files.createTempFile(dest.getParent(), ".incoming-", ".tmp");
        try {
          Files.write(temp, data);
          try {
            Files.move(temp, dest, StandardCopyOption.ATOMIC_MOVE);
          } catch (FileAlreadyExistsException e) {
            Problem.require(valid(h), 409, "证据文件冲突");
          }
        } finally {
          Files.deleteIfExists(temp);
        }
      }
      rows.insert(h, data.length, type);
      return h;
    } catch (java.io.IOException e) {
      throw new IllegalStateException("证据文件保存失败", e);
    }
  }

  public byte[] read(String h) {
    try {
      byte[] b = Files.readAllBytes(path(h));
      Problem.require(Digests.sha256(b).equals(h), 409, "证据文件摘要不符，不能作为可信依据");
      return b;
    } catch (java.io.IOException e) {
      throw new Problem(409, "证据文件缺失，请恢复备份");
    }
  }

  public boolean valid(String h) {
    try {
      return Digests.sha256(Files.readAllBytes(path(h))).equals(h);
    } catch (Exception e) {
      return false;
    }
  }
}

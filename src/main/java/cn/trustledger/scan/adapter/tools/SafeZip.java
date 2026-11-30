package cn.trustledger.scan.adapter.tools;

import java.io.*;
import java.nio.*;
import java.nio.file.*;
import java.util.zip.*;

public final class SafeZip {
  public static void extract(byte[] zip, Path dest) throws Exception {
    // Reject links, encrypted and ZIP64 archives before extracting any entries.
    ByteBuffer b = ByteBuffer.wrap(zip).order(ByteOrder.LITTLE_ENDIAN);
    int end = -1;
    for (int p = zip.length - 22; p >= Math.max(0, zip.length - 65557); p--)
      if (b.getInt(p) == 0x06054b50
          && p + 22 + Short.toUnsignedInt(b.getShort(p + 20)) == zip.length) {
        end = p;
        break;
      }
    if (end < 0) throw new IllegalArgumentException("文件不是完整的 ZIP 压缩包");
    int entries = Short.toUnsignedInt(b.getShort(end + 10));
    long offset = Integer.toUnsignedLong(b.getInt(end + 16));
    if (entries < 1 || entries > 10000 || offset > zip.length - 46)
      throw new IllegalArgumentException("压缩包条目或格式超出限制");
    int p = (int) offset;
    for (int i = 0; i < entries; i++) {
      if (p < 0 || p > zip.length - 46 || b.getInt(p) != 0x02014b50)
        throw new IllegalArgumentException("压缩包目录损坏");
      int mode = (b.getInt(p + 38) >>> 16) & 0170000;
      if (mode == 0120000 || (b.getShort(p + 8) & 1) != 0)
        throw new IllegalArgumentException("不接受符号链接或加密压缩包");
      p +=
          46
              + Short.toUnsignedInt(b.getShort(p + 28))
              + Short.toUnsignedInt(b.getShort(p + 30))
              + Short.toUnsignedInt(b.getShort(p + 32));
    }
    Files.createDirectories(dest);
    Path base = dest.toAbsolutePath().normalize();
    long total = 0;
    int count = 0;
    try (ZipInputStream in = new ZipInputStream(new ByteArrayInputStream(zip))) {
      ZipEntry e;
      while ((e = in.getNextEntry()) != null) {
        if (++count > 10000) throw new IllegalArgumentException("压缩包文件过多");
        String name = e.getName();
        if (name.isBlank() || name.contains("\\") || name.matches("^[A-Za-z]:.*"))
          throw new IllegalArgumentException("压缩包路径无效");
        Path rel = Path.of(name);
        Path out = base.resolve(rel).normalize();
        if (rel.isAbsolute() || !out.startsWith(base) || rel.toString().contains(".."))
          throw new IllegalArgumentException("拒绝越界解压路径");
        if (e.isDirectory()) {
          Files.createDirectories(out);
          continue;
        }
        Files.createDirectories(out.getParent());
        try (OutputStream stream = Files.newOutputStream(out, StandardOpenOption.CREATE_NEW)) {
          byte[] data = new byte[8192];
          int n;
          while ((n = in.read(data)) != -1) {
            total += n;
            if (total > 512L * 1024 * 1024) throw new IllegalArgumentException("解压总大小超过 512 MB");
            stream.write(data, 0, n);
          }
        }
      }
    }
    if (count != entries) throw new IllegalArgumentException("压缩包目录与内容不一致");
  }
}

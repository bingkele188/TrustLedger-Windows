package cn.trustledger.platform.adapter.crypto;

import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.PosixFilePermissions;
import java.security.*;
import java.util.*;
import javax.crypto.*;
import javax.crypto.spec.*;

final class Encryption {
  private static final SecureRandom RANDOM = new SecureRandom();
  static final int ITERATIONS = 310_000;
  final byte[] master;

  Encryption(Path runtime) throws Exception {
    Files.createDirectories(runtime);
    privateMode(runtime, true);
    Path path = runtime.resolve("master.key");
    if (!Files.exists(path)) {
      Files.createFile(
          path, PosixFilePermissions.asFileAttribute(PosixFilePermissions.fromString("rw-------")));
      Files.write(path, random(32));
    }
    master = Files.readAllBytes(path);
    if (master.length != 32) throw new IllegalStateException("Invalid local key");
    privateMode(path, false);
  }

  static void privateMode(Path p, boolean dir) throws Exception {
    Files.setPosixFilePermissions(
        p, PosixFilePermissions.fromString(dir ? "rwx------" : "rw-------"));
  }

  static byte[] random(int n) {
    byte[] b = new byte[n];
    RANDOM.nextBytes(b);
    return b;
  }

  static String token() {
    return HexFormat.of().formatHex(random(32));
  }

  static String hash(byte[] data) {
    try {
      return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(data));
    } catch (Exception e) {
      throw new IllegalStateException(e);
    }
  }

  static String hash(String text) {
    return hash(text.getBytes(StandardCharsets.UTF_8));
  }

  static String password(String plain) throws Exception {
    if (plain == null || plain.length() < 10 || plain.length() > 128)
      throw new IllegalArgumentException("密码长度须为 10—128 位");
    byte[] salt = random(16);
    return ITERATIONS
        + ":"
        + Base64.getEncoder().encodeToString(salt)
        + ":"
        + Base64.getEncoder().encodeToString(derive(plain, salt, ITERATIONS));
  }

  static boolean matches(String plain, String encoded) {
    try {
      String[] p = encoded.split(":");
      int n = Integer.parseInt(p[0]);
      return MessageDigest.isEqual(
          Base64.getDecoder().decode(p[2]), derive(plain, Base64.getDecoder().decode(p[1]), n));
    } catch (Exception e) {
      return false;
    }
  }

  private static byte[] derive(String p, byte[] salt, int n) throws Exception {
    return SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")
        .generateSecret(new PBEKeySpec(p.toCharArray(), salt, n, 256))
        .getEncoded();
  }

  String encrypt(String plain) throws Exception {
    byte[] iv = random(12);
    Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
    c.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(master, "AES"), new GCMParameterSpec(128, iv));
    byte[] data = c.doFinal(plain.getBytes(StandardCharsets.UTF_8));
    byte[] out = new byte[12 + data.length];
    System.arraycopy(iv, 0, out, 0, 12);
    System.arraycopy(data, 0, out, 12, data.length);
    return Base64.getEncoder().encodeToString(out);
  }

  String decrypt(String encoded) throws Exception {
    byte[] a = Base64.getDecoder().decode(encoded);
    Cipher c = Cipher.getInstance("AES/GCM/NoPadding");
    c.init(
        Cipher.DECRYPT_MODE,
        new SecretKeySpec(master, "AES"),
        new GCMParameterSpec(128, Arrays.copyOfRange(a, 0, 12)));
    return new String(c.doFinal(Arrays.copyOfRange(a, 12, a.length)), StandardCharsets.UTF_8);
  }
}

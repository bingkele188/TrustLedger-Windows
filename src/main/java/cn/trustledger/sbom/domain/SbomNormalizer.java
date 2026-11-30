package cn.trustledger.sbom.domain;

import cn.trustledger.platform.domain.Problem;
import com.fasterxml.jackson.databind.*;
import java.util.*;

/** Document-local references are preserved; missing dependency declarations are never guessed. */
public final class SbomNormalizer {
  public record Inventory(
      List<Map<String, Object>> components, List<Map<String, Object>> dependencies) {}

  public Inventory cyclonedx(JsonNode document) {
    Problem.require("CycloneDX".equals(document.path("bomFormat").asText()), 400, "CycloneDX格式无效");
    List<Map<String, Object>> components = new ArrayList<>(), dependencies = new ArrayList<>();
    Set<String> ids = new HashSet<>();
    walk(document.path("components"), components, ids);
    for (JsonNode n : document.path("dependencies")) {
      String from = n.path("ref").asText();
      for (JsonNode dep : n.path("dependsOn")) {
        String to = dep.asText();
        if (!from.isBlank() && !to.isBlank())
          dependencies.add(
              Map.of("from", from, "to", to, "relation", "DEPENDS_ON", "heuristic", false));
      }
    }
    return new Inventory(components, dependencies);
  }

  private void walk(JsonNode items, List<Map<String, Object>> out, Set<String> ids) {
    for (JsonNode n : items) {
      String id = n.path("bom-ref").asText(), name = n.path("name").asText();
      Problem.require(
          !id.isBlank() && id.length() <= 255 && ids.add(id) && !name.isBlank(),
          400,
          "SBOM包含缺失、重复或过长的组件引用");
      Map<String, Object> row = new LinkedHashMap<>();
      row.put("ref", id);
      row.put("name", name);
      row.put("version", n.path("version").asText());
      row.put("purl", n.path("purl").asText());
      String p = n.path("purl").asText();
      row.put(
          "ecosystem",
          p.startsWith("pkg:") && p.contains("/")
              ? p.substring(4, p.indexOf('/'))
              : n.path("type").asText("unknown"));
      row.put("licenses", n.path("licenses").toString());
      out.add(row);
      walk(n.path("components"), out, ids);
    }
  }
}

package cn.trustledger;

import static org.junit.jupiter.api.Assertions.*;

import cn.trustledger.platform.application.Json;
import cn.trustledger.platform.domain.Problem;
import cn.trustledger.sbom.adapter.schema.OfficialSchemaValidation;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class SchemaValidationTest {
  final OfficialSchemaValidation validator = new OfficialSchemaValidation();

  byte[] fixture(String name) throws Exception {
    return getClass().getResourceAsStream("/sbom/" + name + ".json").readAllBytes();
  }

  @Test
  void generatedSpdxMatchesOfficialSchema() throws Exception {
    validator.validate(fixture("spdx"));
  }

  @Test
  void generatedCycloneDxMatchesOfficialSchema() throws Exception {
    validator.validate(fixture("cyclonedx"));
  }

  @Test
  void missingRequiredSpdxPropertyIsRejected() throws Exception {
    var d = (ObjectNode) Json.tree(new String(fixture("spdx"), StandardCharsets.UTF_8));
    d.remove("SPDXID");
    assertThrows(
        Problem.class, () -> validator.validate(Json.write(d).getBytes(StandardCharsets.UTF_8)));
  }

  @Test
  void wrongComponentTypeIsRejected() throws Exception {
    var d = (ObjectNode) Json.tree(new String(fixture("cyclonedx"), StandardCharsets.UTF_8));
    ((ObjectNode) d.path("components").get(0)).put("version", 123);
    assertThrows(
        Problem.class, () -> validator.validate(Json.write(d).getBytes(StandardCharsets.UTF_8)));
  }

  @Test
  void uploadedSchemaUrlIsNeverUsed() throws Exception {
    var d = (ObjectNode) Json.tree(new String(fixture("cyclonedx"), StandardCharsets.UTF_8));
    d.put("$schema", "http://127.0.0.1:1/untrusted");
    validator.validate(Json.write(d).getBytes(StandardCharsets.UTF_8));
  }

  @Test
  void unsupportedVersionIsRejected() {
    assertThrows(
        Problem.class,
        () ->
            validator.validate(
                "{\"bomFormat\":\"CycloneDX\",\"specVersion\":\"9.9\"}"
                    .getBytes(StandardCharsets.UTF_8)));
  }
}

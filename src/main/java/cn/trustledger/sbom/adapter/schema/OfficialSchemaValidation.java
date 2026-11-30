package cn.trustledger.sbom.adapter.schema;

import cn.trustledger.platform.application.Json;
import cn.trustledger.platform.domain.Problem;
import cn.trustledger.sbom.port.SbomValidation;
import com.networknt.schema.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import org.springframework.stereotype.Component;

@Component
public class OfficialSchemaValidation implements SbomValidation {
  private final JsonSchemaFactory factory =
      JsonSchemaFactory.getInstance(
          SpecVersion.VersionFlag.V7,
          builder ->
              builder.schemaMappers(
                  m -> m.mapPrefix("http://cyclonedx.org/schema/", "classpath:schemas/")));
  private final Map<String, JsonSchema> schemas = new java.util.concurrent.ConcurrentHashMap<>();

  public void validate(byte[] bytes) {
    var document = Json.tree(new String(bytes, StandardCharsets.UTF_8));
    String name;
    if ("SPDX-2.3".equals(document.path("spdxVersion").asText())) name = "spdx-2.3.schema.json";
    else if ("CycloneDX".equals(document.path("bomFormat").asText())
        && List.of("1.6", "1.7").contains(document.path("specVersion").asText()))
      name = "bom-" + document.path("specVersion").asText() + ".schema.json";
    else throw new Problem(400, "支持 SPDX 2.3 JSON、CycloneDX 1.6 或 1.7 JSON");
    // Select a bundled official schema. Never resolve the uploaded document's $schema URL.
    var schema =
        schemas.computeIfAbsent(
            name,
            n ->
                factory.getSchema(
                    SchemaLocation.of("classpath:schemas/" + n),
                    SchemaValidatorsConfig.builder().failFast(false).build()));
    var errors =
        schema.validate(
            document, context -> context.getExecutionConfig().setFormatAssertionsEnabled(true));
    if (!errors.isEmpty())
      throw new Problem(400, "SBOM 未通过官方格式校验：" + errors.iterator().next().getMessage());
  }
}

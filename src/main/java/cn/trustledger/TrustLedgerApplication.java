package cn.trustledger;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication(
    exclude =
        org.springframework.boot.autoconfigure.security.servlet.UserDetailsServiceAutoConfiguration
            .class)
@EnableScheduling
public class TrustLedgerApplication {
  public static void main(String[] args) throws Exception {
    if (args.length > 1 && "--validate-sbom".equals(args[0])) {
      var validator = new cn.trustledger.sbom.adapter.schema.OfficialSchemaValidation();
      for (int i = 1; i < args.length; i++)
        validator.validate(java.nio.file.Files.readAllBytes(java.nio.file.Path.of(args[i])));
      System.out.println("Official schema validation passed: " + (args.length - 1));
      return;
    }
    SpringApplication.run(TrustLedgerApplication.class, args);
  }
}

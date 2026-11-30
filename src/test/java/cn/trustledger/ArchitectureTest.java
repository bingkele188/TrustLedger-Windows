package cn.trustledger;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.*;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.*;
import org.junit.jupiter.api.Test;

class ArchitectureTest {
  final JavaClasses classes =
      new ClassFileImporter()
          .withImportOption(ImportOption.Predefined.DO_NOT_INCLUDE_TESTS)
          .importPackages("cn.trustledger");

  @Test
  void applicationCannotReintroduceNativeRpcTlsLifecycle() {
    noClasses().should().dependOnClassesThat().haveFullyQualifiedName("org.fisco.bcos.sdk.v3.BcosSDK").check(classes);
    noClasses().should().dependOnClassesThat().resideInAnyPackage("org.fisco.bcos.sdk.jni.rpc..", "org.fisco.bcos.sdk.v3.client..").check(classes);
  }

  @Test
  void controllersHaveNoPersistenceOrSdkDependencies() {
    noClasses()
        .that()
        .resideInAPackage("..api..")
        .should()
        .dependOnClassesThat()
        .resideInAnyPackage("..adapter..", "java.sql..", "org.apache.ibatis..", "org.fisco.bcos..")
        .check(classes);
  }

  @Test
  void businessServicesDependOnPortsNotConcreteAdapters() {
    noClasses()
        .that()
        .resideInAPackage("..application..")
        .should()
        .dependOnClassesThat()
        .resideInAPackage("..adapter..")
        .check(classes);
  }

  @Test
  void domainDoesNotDependOnWebPersistenceOrBlockchainFrameworks() {
    noClasses()
        .that()
        .resideInAPackage("..domain..")
        .should()
        .dependOnClassesThat()
        .resideInAnyPackage(
            "org.springframework..", "org.apache.ibatis..", "org.fisco.bcos..", "java.sql..")
        .check(classes);
  }
}

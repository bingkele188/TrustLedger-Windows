package cn.trustledger;

import static org.junit.jupiter.api.Assertions.*;

import cn.trustledger.platform.adapter.chain.OperationPayload;
import cn.trustledger.platform.port.Blockchain;
import org.junit.jupiter.api.Test;

class OperationPayloadTest {
  @Test
  void matchingActorAndPayloadAccepted() {
    OperationPayload.requireMatch("ab", new byte[] {(byte) 0xab}, "0x123", "0x123");
  }

  @Test
  void sameOperationWithChangedPayloadRejected() {
    assertThrows(
        Blockchain.Rejected.class,
        () -> OperationPayload.requireMatch("ab", new byte[] {(byte) 0xac}, "0x123", "0x123"));
  }

  @Test
  void matchingPayloadFromAnotherActorRejected() {
    assertThrows(
        Blockchain.Rejected.class,
        () -> OperationPayload.requireMatch("ab", new byte[] {(byte) 0xab}, "0x123", "0x456"));
  }
}

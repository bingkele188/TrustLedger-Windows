package cn.trustledger.publication.application;

import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;
import org.junit.jupiter.api.Test;

class PublicationDeadlineTest {
  @Test
  void staleChainTimestampDoesNotShortenSigningWindow() {
    Instant oldBlock = Instant.parse("2026-11-30T01:18:11Z");
    Instant now = Instant.parse("2026-11-30T03:01:02Z");
    Instant deadline = Instant.parse("2026-11-30T03:11:02Z");
    assertEquals(Long.toString(deadline.toEpochMilli()),
        PublicationService.signingDeadline(oldBlock.toEpochMilli(), now));
    assertEquals(Long.toString(deadline.getEpochSecond()),
        PublicationService.signingDeadline(oldBlock.getEpochSecond(), now));
  }
}

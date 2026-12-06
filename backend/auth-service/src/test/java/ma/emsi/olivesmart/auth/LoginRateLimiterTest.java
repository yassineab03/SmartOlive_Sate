package ma.emsi.olivesmart.auth;

import org.junit.jupiter.api.Test;
import java.nio.file.Path;
import java.time.*;
import static org.assertj.core.api.Assertions.*;

class LoginRateLimiterTest {
    @Test void limitsAccountAcrossAddressesAndAddressAcrossAccounts() {
        var config=new AuthProperties("issuer","audience",Duration.ofMinutes(15),Duration.ofDays(7),Path.of("unused"),false,
                2,3,Duration.ofMinutes(1),new AuthProperties.Bootstrap(false,"admin@example.test",""));
        Clock clock=Clock.fixed(Instant.parse("2026-01-01T00:00:00Z"),ZoneOffset.UTC);
        var accounts=new LoginRateLimiter(config,clock);
        accounts.check("one@example.test","address1"); accounts.check("one@example.test","address2");
        assertThatThrownBy(() -> accounts.check("one@example.test","address3")).isInstanceOf(ApiFailure.class)
                .extracting(failure -> ((ApiFailure)failure).status).isEqualTo(429);
        var addresses=new LoginRateLimiter(config,clock);
        addresses.check("a@example.test","same"); addresses.check("b@example.test","same"); addresses.check("c@example.test","same");
        assertThatThrownBy(() -> addresses.check("d@example.test","same")).isInstanceOf(ApiFailure.class);
    }
}

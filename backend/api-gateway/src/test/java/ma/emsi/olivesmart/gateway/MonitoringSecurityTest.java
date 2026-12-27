package ma.emsi.olivesmart.gateway;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.reactive.server.WebTestClient;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = "olivesmart.metrics.password=test-only-collector-secret-827456")
@ActiveProfiles("monitoring")
class MonitoringSecurityTest {
    @LocalServerPort int port;
    private WebTestClient client() {
        return WebTestClient.bindToServer().baseUrl("http://127.0.0.1:" + port).build();
    }
    @Test void collectorCredentialsRequired() {
        client().get().uri("/actuator/prometheus").exchange().expectStatus().isUnauthorized();
        client().get().uri("/actuator/prometheus").headers(h -> h.setBasicAuth("prometheus", "wrong"))
                .exchange().expectStatus().isUnauthorized();
        client().get().uri("/actuator/prometheus")
                .headers(h -> h.setBasicAuth("prometheus", "test-only-collector-secret-827456"))
                .exchange().expectStatus().isOk();
    }
    @Test void collectorCannotAccessBusinessApis() {
        client().get().uri("/api/parcels")
                .headers(h -> h.setBasicAuth("prometheus", "test-only-collector-secret-827456"))
                .exchange().expectStatus().isUnauthorized();
        client().get().uri("/actuator/health").exchange().expectStatus().isOk();
    }
}

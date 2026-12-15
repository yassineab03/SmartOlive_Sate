package ma.emsi.olivesmart.gateway;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.test.web.reactive.server.WebTestClient;

import static org.assertj.core.api.Assertions.assertThat;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class GatewayApplicationTest {
    @LocalServerPort
    int port;

    private WebTestClient client() {
        return WebTestClient.bindToServer().baseUrl("http://127.0.0.1:" + port).build();
    }

    @Test
    void startsHttpServer() {
        assertThat(port).isPositive();
    }

    @Test
    void healthIsPublic() {
        client().get().uri("/actuator/health").exchange()
                .expectStatus().isOk()
                .expectBody().jsonPath("$.status").isEqualTo("UP");
    }

    @Test
    void rejectsOtherPathsAndMethods() {
        WebTestClient client = client();
        client.get().uri("/api/parcels").exchange().expectStatus().isUnauthorized();
        client.get().uri("/actuator/health/extra").exchange().expectStatus().isUnauthorized();
        client.post().uri("/actuator/health").exchange().expectStatus().isUnauthorized();
    }
}

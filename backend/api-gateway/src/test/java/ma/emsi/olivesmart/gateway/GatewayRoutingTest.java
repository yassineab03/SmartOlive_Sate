package ma.emsi.olivesmart.gateway;

import java.time.Duration;
import java.time.Instant;
import java.util.Date;
import java.util.List;
import java.util.stream.Stream;

import com.nimbusds.jose.JWSAlgorithm;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;
import org.springframework.security.oauth2.server.resource.authentication.ReactiveJwtAuthenticationConverter;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;
import reactor.netty.DisposableServer;
import reactor.netty.http.server.HttpServer;

@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT,
        properties = "spring.cloud.gateway.server.webflux.httpclient.response-timeout=1s")
class GatewayRoutingTest {
    private static final String ADMIN_TOKEN = TestTokens.sign(c -> c.claim("roles", List.of("ADMIN")));
    private static final String JWKS = "/api/auth/.well-known/jwks.json";
    private static final DisposableServer AUTH = upstream("auth");
    private static final DisposableServer ORCHARD = upstream("orchard");
    private static final DisposableServer ANALYSIS = upstream("analysis");
    private WebTestClient anonymous;
    private WebTestClient client;

    private static DisposableServer upstream(String name) {
        return HttpServer.create().host("127.0.0.1").port(0).handle((request, response) -> {
            response.header("X-Service", name);
            if (request.uri().equals(JWKS)) {
                return response.header("Content-Type", "application/json").sendString(Mono.just(TestTokens.jwks()));
            }
            if (request.uri().equals("/api/auth/me?slow")) {
                return Mono.delay(Duration.ofSeconds(3)).then(response.sendString(Mono.just("late")).then());
            }
            if (request.uri().equals("/api/auth/me?disconnect")) {
                response.withConnection(connection -> connection.dispose());
                return Mono.empty();
            }
            if (request.uri().matches("/api/parcels/[0-9]{3}")) {
                int status = Integer.parseInt(request.uri().substring(request.uri().lastIndexOf('/') + 1));
                return response.status(status).header("Content-Type", "application/json")
                        .sendString(Mono.just("{\"code\":\"upstream_error\"}"));
            }
            response.header("X-Method", request.method().name());
            response.header("X-Uri", request.uri());
            if (("Bearer " + ADMIN_TOKEN).equals(request.requestHeaders().get("Authorization"))) {
                response.header("X-Auth-Received", "true");
            }
            String type = request.requestHeaders().get("Content-Type");
            if (type != null) {
                response.header("Content-Type", type);
            }
            return response.sendString(request.receive().aggregate().asString());
        }).bindNow();
    }

    @DynamicPropertySource
    static void destinations(DynamicPropertyRegistry registry) {
        registry.add("AUTH_ISSUER", () -> TestTokens.ISSUER);
        registry.add("AUTH_JWKS_URI", () -> "http://127.0.0.1:" + AUTH.port() + JWKS);
        registry.add("AUTH_SERVICE_URL", () -> "http://127.0.0.1:" + AUTH.port());
        registry.add("ORCHARD_SERVICE_URL", () -> "http://127.0.0.1:" + ORCHARD.port());
        registry.add("ANALYSIS_SERVICE_URL", () -> "http://127.0.0.1:" + ANALYSIS.port());
    }

    @AfterAll
    static void stopServers() {
        AUTH.disposeNow();
        ORCHARD.disposeNow();
        ANALYSIS.disposeNow();
    }

    @BeforeEach
    void connect(@LocalServerPort int port) {
        anonymous = WebTestClient.bindToServer().baseUrl("http://127.0.0.1:" + port).build();
        client = anonymous.mutate().defaultHeader("Authorization", "Bearer " + ADMIN_TOKEN).build();
    }

    @ParameterizedTest
    @ValueSource(strings = {"/api/parcels", "/api/parcels?page=2&size=15",
            "/api/parcels/abc/observations?year=2025", "/api/admin/imports"})
    void readsFromOrchard(String uri) {
        client.get().uri(uri).exchange().expectStatus().isOk()
                .expectHeader().valueEquals("X-Service", "orchard")
                .expectHeader().valueEquals("X-Method", "GET")
                .expectHeader().valueEquals("X-Uri", uri);
    }

    @ParameterizedTest
    @ValueSource(strings = {"ADMIN", "AGRONOMIST", "FARMER"})
    void forecastRoutesReachAnalysis(String role) {
        String token = TestTokens.sign(c -> c.claim("roles", List.of(role)));
        var user = anonymous.mutate().defaultHeader("Authorization", "Bearer " + token).build();
        for (String path : List.of("/api/parcels/abc/forecasts?page=2&size=5", "/api/parcels/abc/forecasts/xyz")) {
            user.get().uri(path).exchange().expectStatus().isOk()
                .expectHeader().valueEquals("X-Service", "analysis")
                .expectHeader().valueEquals("X-Uri", path);
            unauthorized(anonymous.get().uri(path).exchange());
        }
        user.post().uri("/api/parcels/abc/forecasts").contentType(MediaType.APPLICATION_JSON)
            .bodyValue("{\"targetMonth\":\"2025-02\"}").exchange().expectStatus().isOk()
            .expectHeader().valueEquals("X-Service", "analysis")
            .expectHeader().valueEquals("X-Method", "POST")
            .expectBody(String.class).isEqualTo("{\"targetMonth\":\"2025-02\"}");
        unauthorized(anonymous.post().uri("/api/parcels/abc/forecasts").exchange());
        forbidden(user.delete().uri("/api/parcels/abc/forecasts/xyz").exchange());
    }

    @Test
    void forecastsPreserveBearer() {
        client.get().uri("/api/parcels/abc/forecasts").exchange().expectStatus().isOk()
            .expectHeader().valueEquals("X-Service", "analysis")
            .expectHeader().valueEquals("X-Auth-Received", "true");
    }

    @Test
    void forwardsOriginalBearerToOrchard() {
        client.get().uri("/api/parcels").exchange().expectStatus().isOk()
                .expectHeader().valueEquals("X-Service", "orchard")
                .expectHeader().valueEquals("X-Auth-Received", "true");
    }
    @Test
    void administratorProfileWritesReachAuthAndOtherRolesAreDenied() {
        for (String endpoint : List.of("profile", "password")) {
            String path="/api/auth/me/"+endpoint;
            client.post().uri(path).contentType(MediaType.APPLICATION_JSON).bodyValue("{}")
                    .exchange().expectStatus().isOk().expectHeader().valueEquals("X-Service","auth");
            unauthorized(anonymous.post().uri(path).exchange());
            for (String role : List.of("FARMER","AGRONOMIST")) {
                String token=TestTokens.sign(c -> c.claim("roles",List.of(role)));
                forbidden(anonymous.post().uri(path).headers(h -> h.setBearerAuth(token)).exchange());
            }
        }
    }

    @Test
    void identityHeadersCannotReplaceBearerOrElevateRole() {
        unauthorized(anonymous.get().uri("/api/admin/imports")
                .header("X-User-Id", "550e8400-e29b-41d4-a716-446655440000")
                .header("X-Roles", "ADMIN").exchange());
        String farmer = TestTokens.sign(claims -> claims.claim("roles", List.of("FARMER")));
        forbidden(anonymous.get().uri("/api/admin/imports")
                .headers(headers -> headers.setBearerAuth(farmer))
                .header("X-Roles", "ADMIN").exchange());
    }

    @Test
    void forwardsJsonToAuth() {
        String body = "{\"displayName\":\"Test\"}";
        client.post().uri("/api/auth/users").contentType(MediaType.APPLICATION_JSON)
                .bodyValue(body).exchange()
                .expectStatus().isOk()
                .expectHeader().valueEquals("X-Service", "auth")
                .expectHeader().valueEquals("X-Method", "POST")
                .expectHeader().valueEquals("X-Uri", "/api/auth/users")
                .expectHeader().valueEquals("X-Auth-Received", "true")
                .expectHeader().contentType(MediaType.APPLICATION_JSON)
                .expectBody(String.class).isEqualTo(body);
    }

    @Test
    void forwardsAdminDelete() {
        String path = "/api/admin/parcels/abc/access/xyz";
        client.delete().uri(path).exchange().expectStatus().isOk()
                .expectHeader().valueEquals("X-Service", "orchard")
                .expectHeader().valueEquals("X-Method", "DELETE")
                .expectHeader().valueEquals("X-Uri", path);
    }
    @Test
    void administratorListingsReachTheirServiceAndDenyOtherRoles() {
        for(String path:List.of("/api/auth/users?q=demo&page=1&size=10", "/api/auth/users/abc", "/api/admin/parcels?assignedTo=xyz")) {
            client.get().uri(path).exchange().expectStatus().isOk()
                .expectHeader().valueEquals("X-Service",path.startsWith("/api/auth")?"auth":"orchard")
                .expectHeader().valueEquals("X-Uri",path);
            unauthorized(anonymous.get().uri(path).exchange());
            for(String role:List.of("FARMER","AGRONOMIST")) {
                String token=TestTokens.sign(c -> c.claim("roles",List.of(role)));
                forbidden(anonymous.get().uri(path).headers(h -> h.setBearerAuth(token)).exchange());
            }
        }
    }

    @ParameterizedTest
    @ValueSource(ints = {401, 403, 404, 503})
    void preservesUpstreamErrors(int status) {
        client.get().uri("/api/parcels/" + status).exchange().expectStatus().isEqualTo(status)
                .expectBody().jsonPath("$.code").isEqualTo("upstream_error");
    }

    @Test
    void handlesLostConnection() {
        client.get().uri("/api/auth/me?disconnect").exchange().expectStatus().isEqualTo(503)
                .expectBody().jsonPath("$.code").isEqualTo("service_unavailable");
    }

    @Test
    void handlesResponseTimeout() {
        client.get().uri("/api/auth/me?slow").exchange().expectStatus().isEqualTo(504)
                .expectBody().jsonPath("$.code").isEqualTo("gateway_timeout");
    }

    @ParameterizedTest
    @ValueSource(strings = {"login", "refresh", "logout"})
    void publicPostsReachAuth(String operation) {
        anonymous.post().uri("/api/auth/" + operation).exchange().expectStatus().isOk()
                .expectHeader().valueEquals("X-Service", "auth");
    }

    @Test
    void publicJwksReachesAuth() {
        anonymous.get().uri(JWKS).exchange().expectStatus().isOk()
                .expectBody().jsonPath("$.keys[0].kty").isEqualTo("RSA");
    }

    @Test
    void deniesUnknownPathsAndMethodsEvenWithValidToken() {
        client.get().uri("/api/auth/login").exchange().expectStatus().isForbidden();
        client.post().uri("/api/parcels").exchange().expectStatus().isForbidden();
        client.get().uri("/api/admin/unknown").exchange().expectStatus().isForbidden();
        client.get().uri("/api/parcels/abc/unknown").exchange().expectStatus().isForbidden();
    }

    @Test
    void requiresBearerForBusinessEndpoints() {
        unauthorized(anonymous.get().uri("/api/auth/me").exchange());
        unauthorized(anonymous.get().uri("/api/parcels").exchange());
        unauthorized(anonymous.get().uri("/api/admin/imports").exchange());
        unauthorized(anonymous.post().uri("/api/auth/users").exchange());
    }

    @ParameterizedTest
    @ValueSource(strings = {"ADMIN", "AGRONOMIST", "FARMER"})
    void mapsVerifiedRoles(String role, @Autowired ReactiveJwtDecoder decoder,
                          @Autowired ReactiveJwtAuthenticationConverter converter) {
        String token = TestTokens.sign(c -> c.claim("roles", List.of(role)));
        var authentication = decoder.decode(token).flatMap(converter::convert).block(Duration.ofSeconds(5));
        org.assertj.core.api.Assertions.assertThat(authentication.getAuthorities())
                .extracting(authority -> authority.getAuthority()).containsExactly("ROLE_" + role);
    }

    private static Stream<Arguments> protectedRoutes() {
        return Stream.of("ADMIN", "FARMER", "AGRONOMIST", "ANONYMOUS").flatMap(role -> Stream.of(
                Arguments.of(role, "GET", "/api/auth/me", false),
                Arguments.of(role, "GET", "/api/parcels", false),
                Arguments.of(role, "GET", "/api/parcels/abc", false),
                Arguments.of(role, "GET", "/api/parcels/abc/observations?year=2025", false),
                Arguments.of(role, "POST", "/api/auth/users", true),
                Arguments.of(role, "GET", "/api/admin/imports", true),
                Arguments.of(role, "POST", "/api/admin/imports/parcels", true),
                Arguments.of(role, "POST", "/api/admin/imports/observations", true),
                Arguments.of(role, "POST", "/api/admin/imports/PARCELS/test/complete", true),
                Arguments.of(role, "GET", "/api/admin/parcels/abc/access", true),
                Arguments.of(role, "PUT", "/api/admin/parcels/abc/access/xyz", true),
                Arguments.of(role, "DELETE", "/api/admin/parcels/abc/access/xyz", true)));
    }

    @ParameterizedTest(name = "{0} {1} {2}")
    @MethodSource("protectedRoutes")
    void enforcesAccessMatrix(String role, String method, String path, boolean adminOnly) {
        var request = anonymous.method(HttpMethod.valueOf(method)).uri(path);
        if (role.equals("ANONYMOUS")) {
            unauthorized(request.exchange());
            return;
        }
        String token = TestTokens.sign(c -> c.claim("roles", List.of(role)));
        var response = request.headers(h -> h.setBearerAuth(token)).exchange();
        if (adminOnly && !role.equals("ADMIN")) {
            forbidden(response);
        } else {
            response.expectStatus().isOk().expectHeader().valueEquals("X-Service",
                    path.startsWith("/api/auth/") ? "auth" : "orchard");
        }
    }

    @Test
    void authenticatedWithoutRolesCanOnlyReadOwnIdentityOnProtectedRoutes() {
        String token = TestTokens.sign(c -> c.claim("roles", null));
        var user = anonymous.mutate().defaultHeader("Authorization", "Bearer " + token).build();
        user.get().uri("/api/auth/me").exchange().expectStatus().isOk();
        forbidden(user.get().uri("/api/parcels").exchange());
        forbidden(user.get().uri("/api/admin/imports").exchange());
    }

    private static void forbidden(WebTestClient.ResponseSpec response) {
        response.expectStatus().isForbidden()
                .expectHeader().doesNotExist("X-Service")
                .expectHeader().valueEquals("Cache-Control", "no-store")
                .expectHeader().contentType(MediaType.APPLICATION_JSON)
                .expectBody().jsonPath("$.code").isEqualTo("forbidden")
                .jsonPath("$.message").isEqualTo("Access denied");
    }

    static Stream<String> invalidTokens() {
        return Stream.of(
                "malformed",
                TestTokens.signedWithWrongAlgorithm(),
                TestTokens.sign(TestTokens.generateKey(), JWSAlgorithm.RS256, claims -> {}),
                TestTokens.sign(c -> c.expirationTime(Date.from(Instant.now().minusSeconds(180)))),
                TestTokens.sign(c -> c.expirationTime(null)),
                TestTokens.sign(c -> c.notBeforeTime(Date.from(Instant.now().plusSeconds(180)))),
                TestTokens.sign(c -> c.issuer("https://other.invalid")),
                TestTokens.sign(c -> c.audience("another-api")),
                TestTokens.sign(c -> c.claim("aud", null)),
                TestTokens.sign(c -> c.subject(null)),
                TestTokens.sign(c -> c.subject("not-a-uuid")),
                TestTokens.sign(c -> c.subject("550E8400-E29B-41D4-A716-446655440000")));
    }

    @ParameterizedTest(name = "invalid JWT case {index}")
    @MethodSource("invalidTokens")
    void invalidBearerReturnsJson(String token) {
        unauthorized(anonymous.get().uri("/api/auth/me").headers(h -> h.setBearerAuth(token)).exchange());
    }

    private static void unauthorized(WebTestClient.ResponseSpec response) {
        response.expectStatus().isUnauthorized()
                .expectHeader().valueEquals("WWW-Authenticate", "Bearer")
                .expectHeader().valueEquals("Cache-Control", "no-store")
                .expectHeader().contentType(MediaType.APPLICATION_JSON)
                .expectBody().jsonPath("$.code").isEqualTo("unauthorized")
                .jsonPath("$.message").isEqualTo("Access denied");
    }
}

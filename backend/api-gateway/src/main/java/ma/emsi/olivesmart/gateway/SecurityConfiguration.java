package ma.emsi.olivesmart.gateway;

import java.nio.charset.StandardCharsets;
import java.util.Collection;
import java.util.UUID;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.JwtClaimValidator;
import org.springframework.security.oauth2.jwt.JwtValidators;
import org.springframework.security.oauth2.jwt.NimbusReactiveJwtDecoder;
import org.springframework.security.oauth2.jwt.ReactiveJwtDecoder;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import org.springframework.security.oauth2.server.resource.authentication.ReactiveJwtAuthenticationConverter;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.ServerAuthenticationEntryPoint;
import org.springframework.security.web.server.authorization.ServerAccessDeniedHandler;
import org.springframework.web.server.ServerWebExchange;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

import static org.springframework.http.HttpMethod.*;

@Configuration
class SecurityConfiguration {
    @Bean
    ReactiveJwtDecoder decoder(@Value("${app.issuer}") String issuer, @Value("${app.jwks-uri}") String uri) {
        var decoder = NimbusReactiveJwtDecoder.withJwkSetUri(uri).jwsAlgorithm(SignatureAlgorithm.RS256).build();
        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(issuer),
                new JwtClaimValidator<String>("sub", SecurityConfiguration::canonicalUuid),
                new JwtClaimValidator<Object>("exp", value -> value != null),
                new JwtClaimValidator<Object>("aud", value ->
                        value instanceof Collection<?> audiences && audiences.contains("olivesmart-api"))));
        return decoder;
    }

    private static boolean canonicalUuid(String value) {
        try {
            return value != null && UUID.fromString(value).toString().equals(value);
        } catch (IllegalArgumentException invalid) {
            return false;
        }
    }

    @Bean
    ReactiveJwtAuthenticationConverter authenticationConverter() {
        var roles = new JwtGrantedAuthoritiesConverter();
        roles.setAuthoritiesClaimName("roles");
        roles.setAuthorityPrefix("ROLE_");
        var converter = new ReactiveJwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(jwt -> Flux.fromIterable(roles.convert(jwt)));
        return converter;
    }

    private static Mono<Void> securityError(ServerWebExchange exchange, HttpStatus status, String code) {
        var response = exchange.getResponse();
        response.setStatusCode(status);
        if (status == HttpStatus.UNAUTHORIZED) {
            response.getHeaders().set(HttpHeaders.WWW_AUTHENTICATE, "Bearer");
        }
        response.getHeaders().setContentType(MediaType.APPLICATION_JSON);
        response.getHeaders().setCacheControl("no-store");
        String body = "{\"code\":\"" + code + "\",\"message\":\"Access denied\"}";
        return response.writeWith(Mono.just(response.bufferFactory().wrap(body.getBytes(StandardCharsets.UTF_8))));
    }

    @Bean
    SecurityWebFilterChain security(ServerHttpSecurity http, ReactiveJwtAuthenticationConverter converter) {
        ServerAuthenticationEntryPoint unauthorized = (exchange, exception) ->
                securityError(exchange, HttpStatus.UNAUTHORIZED, "unauthorized");
        ServerAccessDeniedHandler forbidden = (exchange, exception) ->
                securityError(exchange, HttpStatus.FORBIDDEN, "forbidden");
        return http
                // Bearer-only API. No cookie-based authentication at the gateway.
                .csrf(ServerHttpSecurity.CsrfSpec::disable)
                .requestCache(ServerHttpSecurity.RequestCacheSpec::disable)
                .authorizeExchange(rules -> rules
                        .pathMatchers(GET, "/actuator/health", "/api/auth/.well-known/jwks.json").permitAll()
                        .pathMatchers(POST, "/api/auth/login", "/api/auth/refresh", "/api/auth/logout").permitAll()
                        .pathMatchers(GET, "/api/auth/me").authenticated()
                        .pathMatchers(POST, "/api/auth/me/profile", "/api/auth/me/password").hasRole("ADMIN")
                        .pathMatchers(GET, "/api/parcels", "/api/parcels/{id}", "/api/parcels/{id}/observations")
                                .hasAnyRole("ADMIN", "AGRONOMIST", "FARMER")
                        .pathMatchers(GET, "/api/parcels/{id}/forecasts", "/api/parcels/{id}/forecasts/{forecastId}")
                                .hasAnyRole("ADMIN", "AGRONOMIST", "FARMER")
                        .pathMatchers(POST, "/api/parcels/{id}/forecasts").hasAnyRole("ADMIN", "AGRONOMIST", "FARMER")
                        .pathMatchers(POST, "/api/auth/users", "/api/admin/imports/parcels",
                                "/api/admin/imports/observations", "/api/admin/imports/{kind}/{datasetKey}/complete")
                                .hasRole("ADMIN")
                        .pathMatchers(GET, "/api/auth/users", "/api/auth/users/{id}",
                                "/api/admin/imports", "/api/admin/parcels", "/api/admin/parcels/{id}/access").hasRole("ADMIN")
                        .pathMatchers(PUT, "/api/admin/parcels/{id}/access/{userId}").hasRole("ADMIN")
                        .pathMatchers(DELETE, "/api/admin/parcels/{id}/access/{userId}").hasRole("ADMIN")
                        .anyExchange().denyAll())
                .exceptionHandling(errors -> errors.authenticationEntryPoint(unauthorized).accessDeniedHandler(forbidden))
                .oauth2ResourceServer(resource -> resource.authenticationEntryPoint(unauthorized).accessDeniedHandler(forbidden)
                        .jwt(jwt -> jwt.jwtAuthenticationConverter(converter)))
                .build();
    }
}

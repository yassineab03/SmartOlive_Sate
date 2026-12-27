package ma.emsi.olivesmart.gateway;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.authentication.UserDetailsRepositoryReactiveAuthenticationManager;
import org.springframework.security.core.userdetails.MapReactiveUserDetailsService;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.ServerWebExchangeMatchers;
import org.springframework.http.HttpMethod;

/** Dedicated collector account; never grants access to business APIs. */
@Configuration
@Profile("monitoring")
class MonitoringSecurityConfiguration {
    @Bean @Order(0)
    SecurityWebFilterChain monitoringSecurity(ServerHttpSecurity http,
            @Value("${olivesmart.metrics.password}") String password) {
        requireSecret(password);
        var user = User.withUsername("prometheus").password(PasswordEncoderFactories.createDelegatingPasswordEncoder().encode(password)).roles("METRICS").build();
        var manager = new UserDetailsRepositoryReactiveAuthenticationManager(new MapReactiveUserDetailsService(user));
        return http.securityMatcher(ServerWebExchangeMatchers.pathMatchers("/actuator/prometheus"))
                .csrf(ServerHttpSecurity.CsrfSpec::disable)
                .requestCache(ServerHttpSecurity.RequestCacheSpec::disable)
                .authenticationManager(manager)
                .authorizeExchange(a -> a.pathMatchers(HttpMethod.GET, "/actuator/prometheus").hasRole("METRICS")
                        .anyExchange().denyAll())
                .httpBasic(Customizer.withDefaults()).build();
    }
    private static void requireSecret(String password) {
        if (password.length() < 24) throw new IllegalArgumentException("Metrics collector secret must contain at least 24 characters");
    }
}

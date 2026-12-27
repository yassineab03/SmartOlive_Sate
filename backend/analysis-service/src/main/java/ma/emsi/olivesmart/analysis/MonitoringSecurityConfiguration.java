package ma.emsi.olivesmart.analysis;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.core.userdetails.User;
import org.springframework.security.crypto.factory.PasswordEncoderFactories;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.authentication.ProviderManager;
import org.springframework.security.authentication.dao.DaoAuthenticationProvider;
import org.springframework.security.provisioning.InMemoryUserDetailsManager;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.http.HttpMethod;

/** Dedicated collector account; never grants access to business APIs. */
@Configuration
@Profile("monitoring")
class MonitoringSecurityConfiguration {
    @Bean @Order(0)
    SecurityFilterChain monitoringSecurity(HttpSecurity http,
            @Value("${olivesmart.metrics.password}") String password) throws Exception {
        requireSecret(password);
        var user = User.withUsername("prometheus").password(PasswordEncoderFactories.createDelegatingPasswordEncoder().encode(password)).roles("METRICS").build();
        var provider = new DaoAuthenticationProvider(new InMemoryUserDetailsManager(user));
        return http.securityMatcher("/actuator/prometheus")
                .csrf(c -> c.disable()).requestCache(c -> c.disable())
                .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authenticationManager(new ProviderManager(provider))
                .authorizeHttpRequests(a -> a.requestMatchers(HttpMethod.GET, "/actuator/prometheus").hasRole("METRICS")
                        .anyRequest().denyAll())
                .httpBasic(Customizer.withDefaults()).build();
    }
    private static void requireSecret(String password) {
        if (password.length() < 24) throw new IllegalArgumentException("Metrics collector secret must contain at least 24 characters");
    }
}

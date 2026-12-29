package ma.emsi.olivesmart.auth;

import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;
import org.springframework.context.annotation.*;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.crypto.password.*;
import org.springframework.security.oauth2.core.*;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.oauth2.server.resource.authentication.*;
import org.springframework.security.web.SecurityFilterChain;
import jakarta.servlet.http.HttpServletResponse;
import java.time.Clock;
import java.util.Map;
import java.util.UUID;

@Configuration
class SecurityConfiguration {
    @Bean Clock clock() { return Clock.systemUTC(); }
    @Bean PasswordEncoder passwords() {
        return new DelegatingPasswordEncoder("pbkdf2",Map.of("pbkdf2",Pbkdf2PasswordEncoder.defaultsForSpringSecurity_v5_8()));
    }
    @Bean JwtEncoder encoder(SigningKeys keys) {
        return new NimbusJwtEncoder(new ImmutableJWKSet<>(new JWKSet(keys.key())));
    }
    @Bean JwtDecoder decoder(SigningKeys keys, AuthProperties properties) throws Exception {
        NimbusJwtDecoder decoder=NimbusJwtDecoder.withPublicKey(keys.key().toRSAPublicKey()).build();
        OAuth2TokenValidator<Jwt> audience=jwt -> jwt.getAudience().contains(properties.audience())
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(new OAuth2Error("invalid_token","Invalid audience",null));
        JwtClaimValidator<String> subject=new JwtClaimValidator<>("sub",value -> {
            try { return value!=null && UUID.fromString(value).toString().equals(value); }
            catch (IllegalArgumentException invalid) { return false; }
        });
        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(JwtValidators.createDefaultWithIssuer(properties.issuer()),audience,subject));
        return decoder;
    }
    @Bean SecurityFilterChain security(HttpSecurity http) throws Exception {
        JwtGrantedAuthoritiesConverter roles=new JwtGrantedAuthoritiesConverter();
        roles.setAuthoritiesClaimName("roles"); roles.setAuthorityPrefix("ROLE_");
        JwtAuthenticationConverter authentication=new JwtAuthenticationConverter();
        authentication.setJwtGrantedAuthoritiesConverter(roles);
        http.csrf(csrf -> csrf.disable()) // Bearer-only API: no cookie or HTTP Basic authentication.
                .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .requestCache(cache -> cache.disable())
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.GET,"/actuator/health","/api/auth/.well-known/jwks.json").permitAll()
                        .requestMatchers(HttpMethod.POST,"/api/auth/login","/api/auth/refresh","/api/auth/logout").permitAll()
                        .requestMatchers(HttpMethod.GET,"/api/auth/me").authenticated()
                        .requestMatchers(HttpMethod.POST,"/api/auth/users").hasRole("ADMIN")
                        .requestMatchers(HttpMethod.GET,"/api/auth/users","/api/auth/users/{id}").hasRole("ADMIN")
                        .requestMatchers(HttpMethod.POST,"/api/auth/me/profile","/api/auth/me/password").hasRole("ADMIN")
                        .anyRequest().denyAll())
                .exceptionHandling(errors -> errors
                        .authenticationEntryPoint((req,res,error) -> securityError(res,401,"unauthorized"))
                        .accessDeniedHandler((req,res,error) -> securityError(res,403,"forbidden")))
                .oauth2ResourceServer(resource -> resource.jwt(jwt -> jwt.jwtAuthenticationConverter(authentication))
                        .authenticationEntryPoint((req,res,error) -> securityError(res,401,"unauthorized")));
        return http.build();
    }
    private static void securityError(HttpServletResponse response,int status,String code) throws java.io.IOException {
        response.setStatus(status); response.setContentType("application/json");
        response.setHeader("Cache-Control","no-store");
        if (status==401) response.setHeader("WWW-Authenticate","Bearer");
        response.getWriter().write("{\"code\":\""+code+"\",\"message\":\"Access denied\"}");
    }
}

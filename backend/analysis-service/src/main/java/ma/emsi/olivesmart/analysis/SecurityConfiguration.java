package ma.emsi.olivesmart.analysis;
import org.springframework.context.annotation.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.*;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.oauth2.server.resource.authentication.*;
import org.springframework.security.web.SecurityFilterChain;
import jakarta.servlet.http.HttpServletResponse;
import java.util.UUID;

@Configuration
@EnableWebSecurity
class SecurityConfiguration {
    @Bean JwtDecoder decoder(@Value("${app.issuer}") String issuer,@Value("${app.audience}") String audience,@Value("${app.jwks-uri}") String uri) {
        NimbusJwtDecoder decoder=NimbusJwtDecoder.withJwkSetUri(uri).build();
        JwtClaimValidator<String> subject=new JwtClaimValidator<>("sub",value -> {
            try { return value!=null && UUID.fromString(value).toString().equals(value); }
            catch (IllegalArgumentException invalid) { return false; }
        });
        OAuth2TokenValidator<Jwt> aud=jwt -> jwt.getAudience().contains(audience) && jwt.getExpiresAt()!=null
                ? OAuth2TokenValidatorResult.success()
                : OAuth2TokenValidatorResult.failure(new OAuth2Error("invalid_token","Invalid audience or expiry",null));
        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(JwtValidators.createDefaultWithIssuer(issuer),aud,subject));
        return decoder;
    }
    @Bean SecurityFilterChain security(HttpSecurity http) throws Exception {
        var roles=new JwtGrantedAuthoritiesConverter();roles.setAuthoritiesClaimName("roles");roles.setAuthorityPrefix("ROLE_");
        var converter=new JwtAuthenticationConverter();converter.setJwtGrantedAuthoritiesConverter(roles);
        return http.csrf(csrf -> csrf.disable()).requestCache(cache -> cache.disable())
                .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(a -> a.requestMatchers(HttpMethod.GET,"/actuator/health").permitAll()
                                                .requestMatchers(HttpMethod.GET,"/api/parcels/{parcelId}/forecasts","/api/parcels/{parcelId}/forecasts/{forecastId}").hasAnyRole("ADMIN","AGRONOMIST","FARMER")
                        .requestMatchers(HttpMethod.POST,"/api/parcels/{parcelId}/forecasts").hasAnyRole("ADMIN","AGRONOMIST","FARMER")
                        .anyRequest().denyAll())
                .exceptionHandling(e -> e.authenticationEntryPoint((q,r,x)->error(r,401,"unauthorized"))
                        .accessDeniedHandler((q,r,x)->error(r,403,"forbidden")))
                .oauth2ResourceServer(o -> o.jwt(j -> j.jwtAuthenticationConverter(converter))
                        .authenticationEntryPoint((q,r,x)->error(r,401,"unauthorized"))).build();
    }
    private static void error(HttpServletResponse response,int status,String code) throws java.io.IOException {
        response.setStatus(status);response.setContentType("application/json");response.setHeader("Cache-Control","no-store");
        if(status==401)response.setHeader("WWW-Authenticate","Bearer");
        response.getWriter().write("{\"code\":\""+code+"\",\"message\":\"Access denied\"}");
    }
}

package ma.emsi.olivesmart.auth;

import com.nimbusds.jose.jwk.JWKSet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import java.util.*;
import static ma.emsi.olivesmart.auth.Accounts.*;

@RestController
@RequestMapping("/api/auth")
class AuthController {
    record Login(@NotBlank @Email @Size(max=254) String email, @NotBlank @Size(max=128) String password) {}
    record RefreshInput(@NotBlank @Pattern(regexp="[A-Za-z0-9_-]{43}") String refreshToken) {}
    record CreateUser(@NotBlank @Email @Size(max=254) String email,
                      @NotBlank @Size(max=100) String displayName,
                      @NotBlank @Size(min=12,max=128) String password, @NotNull Role role) {}
    private final AuthService service;
    private final LoginRateLimiter limiter;
    private final SigningKeys keys;
    AuthController(AuthService service,LoginRateLimiter limiter,SigningKeys keys) {
        this.service=service; this.limiter=limiter; this.keys=keys;
    }
    @PostMapping("/login")
    ResponseEntity<AuthService.Session> login(@Valid @RequestBody Login input,HttpServletRequest request) {
        limiter.check(AuthService.normalize(input.email()),request.getRemoteAddr());
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(service.login(input.email(),input.password()));
    }
    @PostMapping("/refresh")
    ResponseEntity<AuthService.Session> refresh(@Valid @RequestBody RefreshInput input) {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(service.refresh(input.refreshToken()));
    }
    @PostMapping("/logout")
    ResponseEntity<Void> logout(@Valid @RequestBody RefreshInput input) {
        service.logout(input.refreshToken()); return ResponseEntity.noContent().build();
    }
    @GetMapping("/me")
    AuthService.Identity me(@AuthenticationPrincipal Jwt jwt) { return service.me(UUID.fromString(jwt.getSubject())); }
    @PostMapping("/users")
    @ResponseStatus(HttpStatus.CREATED)
    AuthService.Identity create(@AuthenticationPrincipal Jwt jwt,@Valid @RequestBody CreateUser input) {
        return service.createUser(UUID.fromString(jwt.getSubject()),input.email(),input.displayName(),input.password(),input.role());
    }
    @GetMapping("/.well-known/jwks.json")
    Map<String,Object> jwks() { return new JWKSet(keys.key().toPublicJWK()).toJSONObject(); }
}

package ma.emsi.olivesmart.auth;

import com.nimbusds.jose.jwk.JWKSet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.validation.annotation.Validated;
import java.util.*;
import static ma.emsi.olivesmart.auth.Accounts.*;

@RestController
@Validated
@RequestMapping("/api/auth")
class AuthController {
    record Login(@NotBlank @Email @Size(max=254) String email, @NotBlank @Size(max=128) String password) {}
    record RefreshInput(@NotBlank @Pattern(regexp="[A-Za-z0-9_-]{43}") String refreshToken) {}
    record ProfileInput(@NotBlank @Size(max=100) String displayName) {}
    record PasswordInput(@NotBlank @Size(max=128) String currentPassword,
                         @NotBlank @Size(min=12,max=128) String newPassword) {}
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
    @PostMapping("/me/profile")
    AuthService.Identity profile(@AuthenticationPrincipal Jwt jwt,@Valid @RequestBody ProfileInput input) {
        return service.updateProfile(UUID.fromString(jwt.getSubject()),input.displayName());
    }
    @PostMapping("/me/password")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    void password(@AuthenticationPrincipal Jwt jwt,@Valid @RequestBody PasswordInput input,HttpServletRequest request) {
        limiter.check("password:"+jwt.getSubject(),request.getRemoteAddr());
        service.changePassword(UUID.fromString(jwt.getSubject()),input.currentPassword(),input.newPassword());
    }
    @PostMapping("/users")
    @ResponseStatus(HttpStatus.CREATED)
    AuthService.Identity create(@AuthenticationPrincipal Jwt jwt,@Valid @RequestBody CreateUser input) {
        return service.createUser(UUID.fromString(jwt.getSubject()),input.email(),input.displayName(),input.password(),input.role());
    }
    @GetMapping("/users")
    AuthService.UserPage users(@AuthenticationPrincipal Jwt jwt,
            @RequestParam(defaultValue="0") @Min(0) @Max(1000000) int page,
            @RequestParam(defaultValue="20") @Min(1) @Max(100) int size,
            @RequestParam(defaultValue="") @Size(max=100) String q,
            @RequestParam(required=false) Role role) {
        return service.users(UUID.fromString(jwt.getSubject()),page,size,q,role);
    }
    @GetMapping("/users/{id}")
    AuthService.UserSummary user(@AuthenticationPrincipal Jwt jwt,@PathVariable UUID id) {
        return service.user(UUID.fromString(jwt.getSubject()),id);
    }
    @GetMapping("/.well-known/jwks.json")
    Map<String,Object> jwks() { return new JWKSet(keys.key().toPublicJWK()).toJSONObject(); }
}

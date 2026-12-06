package ma.emsi.olivesmart.auth;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import java.nio.file.Path;
import java.time.Duration;

@Validated
@ConfigurationProperties("app")
public record AuthProperties(
        @NotBlank String issuer, @NotBlank String audience,
        @NotNull Duration accessTtl, @NotNull Duration refreshTtl,
        @NotNull Path keyDirectory, boolean generateKeys,
        @Min(1) int loginAccountLimit, @Min(1) int loginIpLimit,
        @NotNull Duration loginWindow, @Valid @NotNull Bootstrap bootstrap) {
    public AuthProperties {
        if (accessTtl != null && (accessTtl.isNegative() || accessTtl.isZero() || accessTtl.compareTo(Duration.ofMinutes(30)) > 0))
            throw new IllegalArgumentException("Access token lifetime must be between zero and 30 minutes");
        if (refreshTtl != null && (refreshTtl.isNegative() || refreshTtl.isZero()))
            throw new IllegalArgumentException("Refresh lifetime must be positive");
        if (loginWindow != null && (loginWindow.isNegative() || loginWindow.isZero()))
            throw new IllegalArgumentException("Login window must be positive");
    }
    public record Bootstrap(boolean enabled, @Email @NotBlank String email, String password) {}
}

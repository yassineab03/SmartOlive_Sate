package ma.emsi.olivesmart.auth;

import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.stereotype.Service;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Clock;
import java.time.Instant;
import java.util.*;
import java.nio.charset.StandardCharsets;
import static ma.emsi.olivesmart.auth.Accounts.*;

@Service
class TokenService {
    private final JwtEncoder encoder;
    private final SigningKeys keys;
    private final AuthProperties properties;
    private final Clock clock;
    private final SecureRandom random = new SecureRandom();
    TokenService(JwtEncoder encoder, SigningKeys keys, AuthProperties properties, Clock clock) {
        this.encoder=encoder; this.keys=keys; this.properties=properties; this.clock=clock;
    }
    String access(User user, UUID family) {
        Instant now=clock.instant();
        JwtClaimsSet claims=JwtClaimsSet.builder().issuer(properties.issuer()).subject(user.id().toString())
                .audience(List.of(properties.audience())).issuedAt(now).expiresAt(now.plus(properties.accessTtl()))
                .id(UUID.randomUUID().toString()).claim("roles",List.of(user.role().name()))
                .claim("sid",family.toString()).build();
        return encoder.encode(JwtEncoderParameters.from(JwsHeader.with(SignatureAlgorithm.RS256)
                .keyId(keys.key().getKeyID()).build(), claims)).getTokenValue();
    }
    String newRefresh() {
        byte[] bytes=new byte[32]; random.nextBytes(bytes);
        return Base64.getUrlEncoder().withoutPadding().encodeToString(bytes);
    }
    static String hash(String value) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8))); }
        catch (java.security.NoSuchAlgorithmException impossible) { throw new IllegalStateException(impossible); }
    }
}

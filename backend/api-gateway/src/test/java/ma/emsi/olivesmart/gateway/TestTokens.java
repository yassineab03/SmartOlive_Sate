package ma.emsi.olivesmart.gateway;

import java.time.Instant;
import java.util.Date;
import java.util.List;
import java.util.function.Consumer;

import com.nimbusds.jose.JOSEException;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.RSASSASigner;
import com.nimbusds.jose.jwk.JWKSet;
import com.nimbusds.jose.jwk.RSAKey;
import com.nimbusds.jose.jwk.gen.RSAKeyGenerator;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;

final class TestTokens {
    static final String ISSUER = "https://issuer.invalid";
    private static final RSAKey KEY = generateKey();

    static RSAKey generateKey() {
        try {
            return new RSAKeyGenerator(2048).keyID("test").generate();
        } catch (JOSEException error) {
            throw new IllegalStateException(error);
        }
    }

    static String jwks() {
        return new JWKSet(KEY.toPublicJWK()).toString();
    }

    static String sign(Consumer<JWTClaimsSet.Builder> customize) {
        return sign(KEY, JWSAlgorithm.RS256, customize);
    }

    static String signedWithWrongAlgorithm() {
        return sign(KEY, JWSAlgorithm.RS512, claims -> {});
    }

    static String sign(RSAKey key, JWSAlgorithm algorithm, Consumer<JWTClaimsSet.Builder> customize) {
        Instant now = Instant.now();
        var claims = new JWTClaimsSet.Builder().issuer(ISSUER).audience("olivesmart-api")
                .subject("550e8400-e29b-41d4-a716-446655440000")
                .issueTime(Date.from(now.minusSeconds(600))).expirationTime(Date.from(now.plusSeconds(300)))
                .claim("roles", List.of("FARMER"));
        customize.accept(claims);
        var token = new SignedJWT(new JWSHeader.Builder(algorithm).keyID(key.getKeyID()).build(), claims.build());
        try {
            token.sign(new RSASSASigner(key));
            return token.serialize();
        } catch (JOSEException error) {
            throw new IllegalStateException(error);
        }
    }
}

package ma.emsi.olivesmart.analysis;
import com.nimbusds.jose.jwk.*;
import com.nimbusds.jose.jwk.source.ImmutableJWKSet;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.Test;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.*;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.security.KeyPairGenerator;
import java.security.interfaces.RSAPublicKey;
import java.security.interfaces.RSAPrivateKey;
import java.time.Instant;
import java.util.*;
import static org.assertj.core.api.Assertions.*;
class JwtValidationTest {
    @Test void usesPublicJwksAndRejectsWrongIssuerAudienceExpirySubjectAndSignature() throws Exception {
        var generator=KeyPairGenerator.getInstance("RSA");generator.initialize(2048);var pair=generator.generateKeyPair();
        var key=new RSAKey.Builder((RSAPublicKey)pair.getPublic()).privateKey((RSAPrivateKey)pair.getPrivate()).keyID("test").build();
        var server=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);
        server.createContext("/jwks",request->{var bytes=new JWKSet(key.toPublicJWK()).toString().getBytes(StandardCharsets.UTF_8);request.getResponseHeaders().set("Content-Type","application/json");request.sendResponseHeaders(200,bytes.length);request.getResponseBody().write(bytes);request.close();});
        server.start();
        try {
            var decoder=new SecurityConfiguration().decoder("test-issuer","olivesmart-api","http://127.0.0.1:"+server.getAddress().getPort()+"/jwks");
            var encoder=new NimbusJwtEncoder(new ImmutableJWKSet<>(new JWKSet(key)));
            String user=UUID.randomUUID().toString();
            var valid=token(encoder,"test-issuer","olivesmart-api",user,Instant.now().plusSeconds(300));
            assertThat(decoder.decode(valid).getSubject()).isEqualTo(user);
            for(String invalid:List.of(token(encoder,"other","olivesmart-api",user,Instant.now().plusSeconds(300)),
                    token(encoder,"test-issuer","other",user,Instant.now().plusSeconds(300)),
                    token(encoder,"test-issuer","olivesmart-api",user,Instant.now().minusSeconds(300)),
                    token(encoder,"test-issuer","olivesmart-api","bad",Instant.now().plusSeconds(300)),
                    valid.substring(0,valid.lastIndexOf('.')+1)+"invalid-signature")) {
                assertThatThrownBy(()->decoder.decode(invalid)).isInstanceOf(JwtException.class);
            }
        } finally {server.stop(0);}
    }
    private String token(JwtEncoder encoder,String issuer,String audience,String user,Instant expiry) {
        return encoder.encode(JwtEncoderParameters.from(JwsHeader.with(SignatureAlgorithm.RS256).keyId("test").build(),
                JwtClaimsSet.builder().issuer(issuer).audience(List.of(audience)).subject(user).issuedAt(expiry.minusSeconds(600)).expiresAt(expiry).build())).getTokenValue();
    }
}

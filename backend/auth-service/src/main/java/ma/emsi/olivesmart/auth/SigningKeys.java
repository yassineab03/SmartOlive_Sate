package ma.emsi.olivesmart.auth;

import com.nimbusds.jose.jwk.RSAKey;
import org.springframework.stereotype.Component;
import java.nio.file.*;
import java.nio.file.attribute.PosixFilePermissions;
import java.security.*;
import java.security.interfaces.*;
import java.security.spec.*;
import java.util.Base64;

@Component
class SigningKeys {
    private final RSAKey key;
    SigningKeys(AuthProperties properties) throws Exception {
        Path folder=properties.keyDirectory();
        Path file=folder.resolve("signing-private.key");
        if (!Files.exists(file)) {
            if (!properties.generateKeys()) throw new IllegalStateException("Provision an RSA private key or enable local key generation");
            Files.createDirectories(folder);
            KeyPairGenerator generator=KeyPairGenerator.getInstance("RSA"); generator.initialize(3072);
            byte[] bytes=generator.generateKeyPair().getPrivate().getEncoded();
            if (Files.getFileStore(folder).supportsFileAttributeView("posix")) {
                Files.createFile(file, PosixFilePermissions.asFileAttribute(PosixFilePermissions.fromString("rw-------")));
            } else { Files.createFile(file); }
            Files.write(file, bytes, StandardOpenOption.WRITE);
        }
        RSAPrivateCrtKey privateKey=(RSAPrivateCrtKey)KeyFactory.getInstance("RSA")
                .generatePrivate(new PKCS8EncodedKeySpec(Files.readAllBytes(file)));
        if (privateKey.getModulus().bitLength()<2048) throw new IllegalStateException("RSA key must have at least 2048 bits");
        RSAPublicKey publicKey=(RSAPublicKey)KeyFactory.getInstance("RSA").generatePublic(
                new RSAPublicKeySpec(privateKey.getModulus(), privateKey.getPublicExponent()));
        String kid=Base64.getUrlEncoder().withoutPadding().encodeToString(MessageDigest.getInstance("SHA-256").digest(publicKey.getEncoded()));
        key=new RSAKey.Builder(publicKey).privateKey(privateKey).keyID(kid).build();
    }
    RSAKey key() { return key; }
}

package ma.emsi.olivesmart.auth;

import com.jayway.jsonpath.JsonPath;
import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.oauth2.jose.jws.SignatureAlgorithm;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.*;
import java.time.Instant;
import java.util.*;
import java.util.concurrent.*;
import static org.assertj.core.api.Assertions.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class AuthenticationTest {
    @Autowired MockMvc mvc;
    @Autowired AuthService service;
    @Autowired AccountRepository repository;
    @Autowired PasswordEncoder passwords;
    @Autowired JdbcTemplate jdbc;
    @Autowired JwtEncoder encoder;
    @Autowired JwtDecoder decoder;
    @Autowired AuthProperties properties;
    UUID user;
    String email;
    static final String PASSWORD="Test-only-Password-827!";

    @BeforeEach void account() {
        email=UUID.randomUUID()+"@example.test";
        user=service.insertUser(email,"Test farmer",PASSWORD,Accounts.Role.FARMER).id();
    }
    Map<String,Object> login() throws Exception {
        String body=mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\""+email+"\",\"password\":\""+PASSWORD+"\"}"))
                .andExpect(status().isOk()).andExpect(header().string("Cache-Control","no-store"))
                .andReturn().getResponse().getContentAsString();
        return JsonPath.parse(body).read("$");
    }
    ResultActions refresh(String token) throws Exception {
        return mvc.perform(post("/api/auth/refresh").contentType(MediaType.APPLICATION_JSON)
                .content("{\"refreshToken\":\""+token+"\"}"));
    }
    @Test void loginProducesVerifiableAccessAndHashedRefresh() throws Exception {
        var session=login();
        Jwt jwt=decoder.decode((String)session.get("accessToken"));
        assertThat(jwt.getSubject()).isEqualTo(user.toString());
        assertThat(jwt.getAudience()).contains(properties.audience());
        assertThat(jwt.getClaimAsStringList("roles")).containsExactly("FARMER");
        var account=repository.byId(user).orElseThrow();
        assertThat(account.passwordHash()).doesNotContain(PASSWORD);
        assertThat(passwords.matches(PASSWORD,account.passwordHash())).isTrue();
        String hash=jdbc.queryForObject("SELECT token_hash FROM auth_refresh_tokens WHERE family_id = ?",String.class,
                UUID.fromString(jwt.getClaimAsString("sid")));
        assertThat(hash).isEqualTo(TokenService.hash((String)session.get("refreshToken")));
        assertThat(hash).isNotEqualTo(session.get("refreshToken"));
        mvc.perform(get("/api/auth/me").header("Authorization","Bearer "+session.get("accessToken")))
                .andExpect(status().isOk()).andExpect(jsonPath("$.id").value(user.toString()))
                .andExpect(jsonPath("$.roles[0]").value("FARMER"))
                .andExpect(jsonPath("$.passwordHash").doesNotExist());
    }
    @Test void wrongPasswordAndMissingUserHaveSameError() throws Exception {
        for (String address:List.of(email,"unknown@example.test")) {
            mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                    .content("{\"email\":\""+address+"\",\"password\":\"wrong\"}"))
                    .andExpect(status().isUnauthorized()).andExpect(jsonPath("$.code").value("invalid_credentials"));
        }
    }
    @Test void missingMalformedAndTamperedAccessAreRejected() throws Exception {
        mvc.perform(get("/api/auth/me")).andExpect(status().isUnauthorized());
        mvc.perform(get("/api/auth/me").header("Authorization","Bearer broken")).andExpect(status().isUnauthorized());
        String token=(String)login().get("accessToken");
        String[] parts=token.split("\\.");
        parts[1]=Base64.getUrlEncoder().withoutPadding().encodeToString("{\"sub\":\"admin\"}".getBytes());
        mvc.perform(get("/api/auth/me").header("Authorization","Bearer "+String.join(".",parts)))
                .andExpect(status().isUnauthorized());
    }
    String signed(String issuer,String audience,Instant expiry) {
        return encoder.encode(JwtEncoderParameters.from(JwsHeader.with(SignatureAlgorithm.RS256).build(),
                JwtClaimsSet.builder().issuer(issuer).subject(user.toString()).audience(List.of(audience))
                        .issuedAt(expiry.minusSeconds(600)).expiresAt(expiry).claim("roles",List.of("FARMER")).build())).getTokenValue();
    }
    @Test void expiredWrongIssuerAndWrongAudienceAreRejected() throws Exception {
        for (String token:List.of(
                signed(properties.issuer(),properties.audience(),Instant.now().minusSeconds(300)),
                signed("https://untrusted.example",properties.audience(),Instant.now().plusSeconds(300)),
                signed(properties.issuer(),"other-api",Instant.now().plusSeconds(300)))) {
            mvc.perform(get("/api/auth/me").header("Authorization","Bearer "+token)).andExpect(status().isUnauthorized());
        }
    }
    @Test void signedTokenWithMalformedSubjectIsRejected() throws Exception {
        String token=encoder.encode(JwtEncoderParameters.from(JwsHeader.with(SignatureAlgorithm.RS256).build(),
                JwtClaimsSet.builder().issuer(properties.issuer()).subject("not-a-user-id")
                        .audience(List.of(properties.audience())).expiresAt(Instant.now().plusSeconds(300)).build())).getTokenValue();
        mvc.perform(get("/api/auth/me").header("Authorization","Bearer "+token)).andExpect(status().isUnauthorized());
    }
    @Test void refreshRotatesAndReplayingOldTokenRevokesFamily() throws Exception {
        String first=(String)login().get("refreshToken");
        String response=refresh(first).andExpect(status().isOk()).andReturn().getResponse().getContentAsString();
        String second=JsonPath.read(response,"$.refreshToken");
        assertThat(second).isNotEqualTo(first);
        refresh(first).andExpect(status().isUnauthorized());
        refresh(second).andExpect(status().isUnauthorized());
    }
    @Test void logoutIsIdempotentAndRevokesRefresh() throws Exception {
        String token=(String)login().get("refreshToken");
        for (int n=0;n<2;n++) mvc.perform(post("/api/auth/logout").contentType(MediaType.APPLICATION_JSON)
                .content("{\"refreshToken\":\""+token+"\"}")).andExpect(status().isNoContent());
        refresh(token).andExpect(status().isUnauthorized());
    }
    @Test void expiredRefreshAndDisabledAccountAreRejected() throws Exception {
        var session=login();
        jdbc.update("UPDATE auth_refresh_families SET expires_at = ? WHERE user_id = ?",java.sql.Timestamp.from(Instant.now().minusSeconds(5)),user);
        refresh((String)session.get("refreshToken")).andExpect(status().isUnauthorized());
        jdbc.update("UPDATE auth_users SET enabled = false WHERE id = ?",user);
        mvc.perform(get("/api/auth/me").header("Authorization","Bearer "+session.get("accessToken"))).andExpect(status().isUnauthorized());
        mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\""+email+"\",\"password\":\""+PASSWORD+"\"}")).andExpect(status().isUnauthorized());
    }
    @Test void farmerCannotCreateAccountsOrEscalateRole() throws Exception {
        String token=(String)login().get("accessToken");
        mvc.perform(post("/api/auth/users").header("Authorization","Bearer "+token).contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\"new@example.test\",\"displayName\":\"New\",\"password\":\""+PASSWORD+"\",\"role\":\"ADMIN\"}"))
                .andExpect(status().isForbidden());
    }
    @Test void profileUpdatesOnlyTheAuthenticatedAdminAndSurvivesAnotherLogin() throws Exception {
        jdbc.update("UPDATE auth_users SET role = 'ADMIN' WHERE id = ?",user);
        String token=(String)login().get("accessToken");
        mvc.perform(post("/api/auth/me/profile").header("Authorization","Bearer "+token)
                .contentType(MediaType.APPLICATION_JSON).content("{\"displayName\":\"  Yassine  \"}"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.displayName").value("Yassine"))
                .andExpect(jsonPath("$.email").value(email)).andExpect(jsonPath("$.roles[0]").value("ADMIN"));
        var next=login();
        mvc.perform(get("/api/auth/me").header("Authorization","Bearer "+next.get("accessToken")))
                .andExpect(jsonPath("$.displayName").value("Yassine"));
        mvc.perform(post("/api/auth/me/profile").header("Authorization","Bearer "+token)
                .contentType(MediaType.APPLICATION_JSON).content("{\"displayName\":\"  \"}"))
                .andExpect(status().isBadRequest());
    }
    @Test void farmerAndAnonymousCannotChangeAdminProfileOrPassword() throws Exception {
        String token=(String)login().get("accessToken");
        for (String endpoint:List.of("profile","password")) {
            String body=endpoint.equals("profile") ? "{\"displayName\":\"Other\"}" :
                    "{\"currentPassword\":\""+PASSWORD+"\",\"newPassword\":\"New-test-password-2026\"}";
            mvc.perform(post("/api/auth/me/"+endpoint).header("Authorization","Bearer "+token)
                    .contentType(MediaType.APPLICATION_JSON).content(body)).andExpect(status().isForbidden());
            mvc.perform(post("/api/auth/me/"+endpoint).contentType(MediaType.APPLICATION_JSON).content(body))
                    .andExpect(status().isUnauthorized());
        }
        assertThat(repository.byId(user).orElseThrow().displayName()).isEqualTo("Test farmer");
    }
    @Test void passwordChangeChecksCurrentPasswordAndRevokesEveryRefreshSession() throws Exception {
        jdbc.update("UPDATE auth_users SET role = 'ADMIN' WHERE id = ?",user);
        var first=login(); var second=login(); String token=(String)first.get("accessToken");
        String nextPassword="New-test-password-2026";
        mvc.perform(post("/api/auth/me/password").header("Authorization","Bearer "+token)
                .contentType(MediaType.APPLICATION_JSON).content("{\"currentPassword\":\"wrong\",\"newPassword\":\""+nextPassword+"\"}"))
                .andExpect(status().isForbidden()).andExpect(jsonPath("$.code").value("current_password_invalid"));
        mvc.perform(post("/api/auth/me/password").header("Authorization","Bearer "+token)
                .contentType(MediaType.APPLICATION_JSON).content("{\"currentPassword\":\""+PASSWORD+"\",\"newPassword\":\"short\"}"))
                .andExpect(status().isBadRequest());
        assertThat(passwords.matches(PASSWORD,repository.byId(user).orElseThrow().passwordHash())).isTrue();
        mvc.perform(post("/api/auth/me/password").header("Authorization","Bearer "+token)
                .contentType(MediaType.APPLICATION_JSON).content("{\"currentPassword\":\""+PASSWORD+"\",\"newPassword\":\""+nextPassword+"\"}"))
                .andExpect(status().isNoContent());
        refresh((String)first.get("refreshToken")).andExpect(status().isUnauthorized());
        refresh((String)second.get("refreshToken")).andExpect(status().isUnauthorized());
        mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\""+email+"\",\"password\":\""+PASSWORD+"\"}"))
                .andExpect(status().isUnauthorized());
        mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\""+email+"\",\"password\":\""+nextPassword+"\"}"))
                .andExpect(status().isOk());
        assertThat(repository.byId(user).orElseThrow().passwordHash()).doesNotContain(nextPassword);
    }
    @Test void adminCanCreateAccountButNoDuplicateEmail() throws Exception {
        jdbc.update("UPDATE auth_users SET role = 'ADMIN' WHERE id = ?",user);
        String token=(String)login().get("accessToken");
        String content="{\"email\":\""+UUID.randomUUID()+"@example.test\",\"displayName\":\"New farmer\",\"password\":\""+PASSWORD+"\",\"role\":\"FARMER\"}";
        mvc.perform(post("/api/auth/users").header("Authorization","Bearer "+token).contentType(MediaType.APPLICATION_JSON).content(content))
                .andExpect(status().isCreated()).andExpect(jsonPath("$.roles[0]").value("FARMER"));
        mvc.perform(post("/api/auth/users").header("Authorization","Bearer "+token).contentType(MediaType.APPLICATION_JSON).content(content))
                .andExpect(status().isConflict());
        jdbc.update("UPDATE auth_users SET role = 'FARMER' WHERE id = ?",user);
        mvc.perform(post("/api/auth/users").header("Authorization","Bearer "+token).contentType(MediaType.APPLICATION_JSON).content(content))
                .andExpect(status().isForbidden());
    }
    @Test void unknownFieldsAndInvalidRefreshAreRejected() throws Exception {
        mvc.perform(post("/api/auth/login").contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\""+email+"\",\"password\":\""+PASSWORD+"\",\"role\":\"ADMIN\"}"))
                .andExpect(status().isBadRequest());
        refresh("short").andExpect(status().isBadRequest());
        refresh("A".repeat(43)).andExpect(status().isUnauthorized());
    }
    @Test void publicJwksNeverContainsPrivateMaterial() throws Exception {
        String json=mvc.perform(get("/api/auth/.well-known/jwks.json")).andExpect(status().isOk())
                .andExpect(jsonPath("$.keys[0].kty").value("RSA")).andExpect(jsonPath("$.keys[0].kid").isNotEmpty())
                .andReturn().getResponse().getContentAsString();
        Map<String,Object> key=JsonPath.read(json,"$.keys[0]");
        assertThat(key.keySet()).doesNotContain("d","p","q","dp","dq","qi");
    }
    @Test void simultaneousRefreshOnlyIssuesOneReplacement() throws Exception {
        String original=(String)login().get("refreshToken");
        try (var executor=Executors.newVirtualThreadPerTaskExecutor()) {
            CountDownLatch start=new CountDownLatch(1);
            Callable<Integer> request=() -> { start.await(); return refresh(original).andReturn().getResponse().getStatus(); };
            var one=executor.submit(request); var two=executor.submit(request); start.countDown();
            assertThat(List.of(one.get(15,TimeUnit.SECONDS),two.get(15,TimeUnit.SECONDS))).containsExactlyInAnyOrder(200,401);
        }
    }
}

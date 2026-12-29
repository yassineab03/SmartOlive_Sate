package ma.emsi.olivesmart.auth;

import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import java.util.UUID;
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@SpringBootTest
@AutoConfigureMockMvc
@ActiveProfiles("test")
class AdminUsersTest {
    @Autowired MockMvc mvc;
    @Autowired AuthService service;
    @Autowired JdbcTemplate jdbc;
    static final String PASSWORD="Admin-list-test-password-2026!";
    String prefix,adminEmail,farmerEmail,agronomistEmail,token;
    UUID adminId,farmerId;
    @BeforeEach void setup() {
        prefix="search"+UUID.randomUUID().toString().substring(0,8);
        adminEmail=prefix+"-admin@example.test";farmerEmail=prefix+"-farmer@example.test";agronomistEmail=prefix+"-agro@example.test";
        adminId=service.insertUser(adminEmail,prefix+" Admin",PASSWORD,Accounts.Role.ADMIN).id();
        farmerId=service.insertUser(farmerEmail,prefix+" Farmer",PASSWORD,Accounts.Role.FARMER).id();
        service.insertUser(agronomistEmail,prefix+" Agronome",PASSWORD,Accounts.Role.AGRONOMIST);
        token=service.login(adminEmail,PASSWORD).accessToken();
    }
    @Test void paginatedSearchAndRoleFilterNeverExposeCredentials() throws Exception {
        String response=mvc.perform(get("/api/auth/users").param("q",prefix.toUpperCase()).param("size","1")
                .header("Authorization","Bearer "+token))
            .andExpect(status().isOk()).andExpect(header().string("Cache-Control",org.hamcrest.Matchers.containsString("no-store")))
            .andExpect(jsonPath("$.totalElements").value(3)).andExpect(jsonPath("$.totalPages").value(3))
            .andExpect(jsonPath("$.items.length()").value(1)).andExpect(jsonPath("$.items[0].email").value(adminEmail))
            .andReturn().getResponse().getContentAsString();
        assertThat(response).doesNotContain("password", "token", PASSWORD);
        mvc.perform(get("/api/auth/users").param("q",prefix).param("size","1").param("page","1")
                .header("Authorization","Bearer "+token)).andExpect(jsonPath("$.items[0].email").value(agronomistEmail));
        mvc.perform(get("/api/auth/users").param("q",prefix).param("role","FARMER")
                .header("Authorization","Bearer "+token)).andExpect(status().isOk())
            .andExpect(jsonPath("$.totalElements").value(1)).andExpect(jsonPath("$.items[0].id").value(farmerId.toString()))
            .andExpect(jsonPath("$.items[0].role").value("FARMER")).andExpect(jsonPath("$.items[0].enabled").value(true));
        mvc.perform(get("/api/auth/users").param("q",prefix).param("page","100")
                .header("Authorization","Bearer "+token)).andExpect(jsonPath("$.items").isEmpty()).andExpect(jsonPath("$.totalElements").value(3));
    }
    @Test void detailIncludesDisabledStatusAndUnknownUserIs404() throws Exception {
        jdbc.update("UPDATE auth_users SET enabled=false WHERE id=?",farmerId);
        mvc.perform(get("/api/auth/users/"+farmerId).header("Authorization","Bearer "+token))
            .andExpect(status().isOk()).andExpect(jsonPath("$.enabled").value(false))
            .andExpect(jsonPath("$.passwordHash").doesNotExist()).andExpect(jsonPath("$.email").value(farmerEmail));
        mvc.perform(get("/api/auth/users/"+UUID.randomUUID()).header("Authorization","Bearer "+token))
            .andExpect(status().isNotFound()).andExpect(jsonPath("$.code").value("user_not_found"));
    }
    @Test void farmerAgronomistAndAnonymousCannotEnumerateAccounts() throws Exception {
        for(String path:new String[]{"/api/auth/users","/api/auth/users/"+farmerId}) {
            mvc.perform(get(path)).andExpect(status().isUnauthorized());
            for(String email:new String[]{farmerEmail,agronomistEmail}) {
                String other=service.login(email,PASSWORD).accessToken();
                mvc.perform(get(path).header("Authorization","Bearer "+other)).andExpect(status().isForbidden());
            }
        }
    }
    @Test void currentAdminRoleAndAccountStateAreCheckedBeyondJwt() throws Exception {
        jdbc.update("UPDATE auth_users SET role='FARMER' WHERE id=?",adminId);
        mvc.perform(get("/api/auth/users").header("Authorization","Bearer "+token)).andExpect(status().isForbidden());
        jdbc.update("UPDATE auth_users SET role='ADMIN',enabled=false WHERE id=?",adminId);
        mvc.perform(get("/api/auth/users").header("Authorization","Bearer "+token)).andExpect(status().isUnauthorized());
    }
    @Test void paginationQueryLengthRoleAndUuidAreValidated() throws Exception {
        for(String query:new String[]{"size=0","size=101","page=-1","page=1000001","role=OWNER","q="+"a".repeat(101)})
            mvc.perform(get("/api/auth/users?"+query).header("Authorization","Bearer "+token)).andExpect(status().isBadRequest());
        mvc.perform(get("/api/auth/users/not-a-uuid").header("Authorization","Bearer "+token)).andExpect(status().isBadRequest());
    }
    @Test void percentAndUnderscoreAreLiteralSearchCharacters() throws Exception {
        service.insertUser(prefix+"-literal@example.test",prefix+" 100%_!",PASSWORD,Accounts.Role.FARMER);
        mvc.perform(get("/api/auth/users").param("q",prefix+" 100%_!").header("Authorization","Bearer "+token))
            .andExpect(status().isOk()).andExpect(jsonPath("$.totalElements").value(1));
        mvc.perform(get("/api/auth/users").param("q",prefix+" ' OR 1=1 --").header("Authorization","Bearer "+token))
            .andExpect(status().isOk()).andExpect(jsonPath("$.items").isEmpty());
    }
}

package ma.emsi.olivesmart.auth;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.webmvc.test.autoconfigure.AutoConfigureMockMvc;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest(properties="olivesmart.metrics.password=test-only-metrics-secret-827456")
@AutoConfigureMockMvc
@ActiveProfiles({"test","monitoring"})
class MonitoringSecurityTest {
    static final String SECRET="test-only-metrics-secret-827456";
    @Autowired MockMvc mvc;
    @Test void realMetricsRequireDedicatedCollectorCredentials() throws Exception {
        mvc.perform(get("/actuator/prometheus")).andExpect(status().isUnauthorized());
        mvc.perform(get("/actuator/prometheus").with(httpBasic("prometheus","wrong"))).andExpect(status().isUnauthorized());
        mvc.perform(get("/actuator/prometheus").with(httpBasic("prometheus",SECRET))).andExpect(status().isOk());
    }
    @Test void collectorCannotReadBusinessOrAdminData() throws Exception {
        for(String path:new String[]{"/api/auth/me","/api/auth/users"})
            mvc.perform(get(path).with(httpBasic("prometheus",SECRET))).andExpect(status().isUnauthorized());
        mvc.perform(get("/actuator/health")).andExpect(status().isOk());
    }
    @Test void invalidCollectorSecretFailsBeforeConfiguringAuthentication() {
        assertThatThrownBy(()->new MonitoringSecurityConfiguration().monitoringSecurity(null,"short"))
            .isInstanceOf(IllegalArgumentException.class);
    }
}

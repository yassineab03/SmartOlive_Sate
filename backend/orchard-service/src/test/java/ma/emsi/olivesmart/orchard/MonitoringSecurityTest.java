package ma.emsi.olivesmart.orchard;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.bind.annotation.*;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.httpBasic;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@WebMvcTest(controllers={OrchardController.class,MonitoringSecurityTest.Probe.class},properties="olivesmart.metrics.password=test-only-metrics-secret-827456")
@Import({SecurityConfiguration.class,MonitoringSecurityConfiguration.class,ApiErrors.class,MonitoringSecurityTest.Probe.class})
@ActiveProfiles("monitoring")
class MonitoringSecurityTest {
    static final String SECRET="test-only-metrics-secret-827456";
    @Autowired MockMvc mvc;
    @MockitoBean OrchardRepository repository;
    @MockitoBean ImportService imports;
    @MockitoBean JwtDecoder decoder;
    @RestController static class Probe {
        @GetMapping("/actuator/prometheus") String metrics(){return "test_fixture_metric 1";}
        @GetMapping("/actuator/health") String health(){return "UP";}
    }
    @Test void collectorChainAuthenticatesWithoutGrantingBusinessAccess() throws Exception {
        mvc.perform(get("/actuator/prometheus")).andExpect(status().isUnauthorized());
        mvc.perform(get("/actuator/prometheus").with(httpBasic("prometheus","wrong"))).andExpect(status().isUnauthorized());
        mvc.perform(get("/actuator/prometheus").with(httpBasic("prometheus",SECRET))).andExpect(status().isOk());
        for(String path:new String[]{"/api/parcels","/api/admin/parcels"})
            mvc.perform(get(path).with(httpBasic("prometheus",SECRET))).andExpect(status().isUnauthorized());
        mvc.perform(get("/actuator/health")).andExpect(status().isOk());
    }
    @Test void shortSecretsAreRejectedAtStartup() {
        assertThatThrownBy(()->new MonitoringSecurityConfiguration().monitoringSecurity(null,"short"))
            .isInstanceOf(IllegalArgumentException.class);
    }
}

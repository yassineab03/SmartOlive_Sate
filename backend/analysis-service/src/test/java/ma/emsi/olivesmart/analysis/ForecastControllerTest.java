package ma.emsi.olivesmart.analysis;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import java.util.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.mockito.Mockito.*;
import static ma.emsi.olivesmart.analysis.ForecastModels.*;

@WebMvcTest(ForecastController.class)
@Import({SecurityConfiguration.class,ApiErrors.class})
class ForecastControllerTest {
    @Autowired MockMvc mvc;
    @MockitoBean ForecastService service;
    @MockitoBean JwtDecoder decoder;
    String path="/api/parcels/"+UUID.randomUUID()+"/forecasts";
    @Test void anonymousRejected() throws Exception {mvc.perform(get(path)).andExpect(status().isUnauthorized());}
    @Test void unknownRoleRejected() throws Exception {
        mvc.perform(get(path).with(jwt().authorities(new SimpleGrantedAuthority("ROLE_OTHER")))).andExpect(status().isForbidden());
    }
    @Test void allowedRolesReadPaginatedResults() throws Exception {
        when(service.page(any(),any(),eq(0),eq(20))).thenReturn(new Page(List.of(),0,20,0,0));
        for(String role:List.of("ADMIN","FARMER","AGRONOMIST"))
            mvc.perform(get(path).with(jwt().authorities(new SimpleGrantedAuthority("ROLE_"+role))))
                .andExpect(status().isOk()).andExpect(jsonPath("$.totalElements").value(0));
    }
    @Test void invalidPaginationRejected() throws Exception {
        mvc.perform(get(path+"?size=101").with(jwt().authorities(new SimpleGrantedAuthority("ROLE_ADMIN"))))
            .andExpect(status().isBadRequest());
    }
    @Test void missingRequestIdOrMalformedMonthRejected() throws Exception {
        for(String body:List.of("{\"targetMonth\":\"2025-02\"}","{\"requestId\":\""+UUID.randomUUID()+"\",\"targetMonth\":\"bad\"}"))
            mvc.perform(post(path).with(jwt().authorities(new SimpleGrantedAuthority("ROLE_ADMIN")))
                .contentType("application/json").content(body)).andExpect(status().isBadRequest());
    }
    @Test void creationUsesAuthenticatedSubject() throws Exception {
        UUID user=UUID.randomUUID();
        mvc.perform(post(path).with(jwt().jwt(j->j.subject(user.toString())).authorities(new SimpleGrantedAuthority("ROLE_FARMER")))
            .contentType("application/json").content("{\"requestId\":\""+UUID.randomUUID()+"\",\"targetMonth\":\"2025-02\"}"))
            .andExpect(status().isOk());
        verify(service).create(any(),eq(user),any(),any());
    }
}

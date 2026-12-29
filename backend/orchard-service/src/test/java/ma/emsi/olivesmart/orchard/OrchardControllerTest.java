package ma.emsi.olivesmart.orchard;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.webmvc.test.autoconfigure.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.security.oauth2.jwt.JwtDecoder;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import java.util.*;
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(OrchardController.class)
@Import({SecurityConfiguration.class,ApiErrors.class})
class OrchardControllerTest {
    @Autowired MockMvc mvc;
    @MockitoBean OrchardRepository repository;
    @MockitoBean ImportService imports;
    @MockitoBean JwtDecoder decoder;
    static final UUID USER=UUID.fromString("11111111-1111-4111-8111-111111111111");
    private org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.JwtRequestPostProcessor farmer(){
        return jwt().jwt(j->j.subject(USER.toString()).claim("roles",List.of("FARMER"))).authorities(new SimpleGrantedAuthority("ROLE_FARMER"));
    }
    @Test void missingTokenIsUnauthorized() throws Exception {mvc.perform(get("/api/parcels")).andExpect(status().isUnauthorized());}
    @Test void farmerCannotImportOrGrant() throws Exception {
        mvc.perform(post("/api/admin/imports/parcels").with(farmer()).contentType("application/json").content("{}"))
                .andExpect(status().isForbidden());
        mvc.perform(put("/api/admin/parcels/"+USER+"/access/"+USER).with(farmer())).andExpect(status().isForbidden());
        verifyNoInteractions(imports);
    }
    @Test void listPassesVerifiedIdentityNotArbitraryHeader() throws Exception {
        when(repository.page(USER,false,0,20)).thenReturn(Map.of("items",List.of(),"totalElements",0));
        mvc.perform(get("/api/parcels").with(farmer()).header("X-User-Id",UUID.randomUUID().toString()))
                .andExpect(status().isOk()).andExpect(jsonPath("$.items").isEmpty());
        verify(repository).page(USER,false,0,20);
    }
    @Test void unknownAndUnauthorizedParcelsUseSame404() throws Exception {
        UUID id=UUID.randomUUID();when(repository.find(id,USER,false)).thenThrow(ApiFailure.notFound());
        mvc.perform(get("/api/parcels/"+id).with(farmer())).andExpect(status().isNotFound()).andExpect(jsonPath("$.code").value("not_found"));
    }
    @Test void paginationAndYearAndUuidAreValidated() throws Exception {
        mvc.perform(get("/api/parcels?size=101").with(farmer())).andExpect(status().isBadRequest());
        mvc.perform(get("/api/parcels?page=-1").with(farmer())).andExpect(status().isBadRequest());
        mvc.perform(get("/api/parcels/"+USER+"/observations?year=1800").with(farmer())).andExpect(status().isBadRequest());
        mvc.perform(get("/api/parcels/bad-uuid").with(farmer())).andExpect(status().isBadRequest());
        verifyNoInteractions(repository);
    }
    @Test void adminSummaryFiltersAreValidatedAndOtherRolesAreDenied() throws Exception {
        var admin=jwt().jwt(j -> j.subject(USER.toString())).authorities(new SimpleGrantedAuthority("ROLE_ADMIN"));
        when(repository.adminPage(1,10,"Doukkala",USER)).thenReturn(Map.of("items",List.of(),"totalElements",0));
        mvc.perform(get("/api/admin/parcels").param("page","1").param("size","10").param("q","Doukkala").param("assignedTo",USER.toString()).with(admin))
            .andExpect(status().isOk()).andExpect(jsonPath("$.totalElements").value(0));
        verify(repository).adminPage(1,10,"Doukkala",USER);
        mvc.perform(get("/api/admin/parcels").with(farmer())).andExpect(status().isForbidden());
        mvc.perform(get("/api/admin/parcels").with(jwt().jwt(j -> j.subject(USER.toString())).authorities(new SimpleGrantedAuthority("ROLE_AGRONOMIST")))).andExpect(status().isForbidden());
        mvc.perform(get("/api/admin/parcels")).andExpect(status().isUnauthorized());
        for(String params:List.of("size=101","page=-1","assignedTo=bad-id","q="+"a".repeat(101)))
            mvc.perform(get("/api/admin/parcels?"+params).with(admin)).andExpect(status().isBadRequest());
        verifyNoMoreInteractions(repository);
    }
}

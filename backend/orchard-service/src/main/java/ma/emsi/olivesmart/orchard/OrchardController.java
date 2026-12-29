package ma.emsi.olivesmart.orchard;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.http.HttpStatus;
import java.util.*;
import static ma.emsi.olivesmart.orchard.ImportModels.*;

@RestController
@Validated
class OrchardController {
    private final OrchardRepository repository;private final ImportService imports;
    OrchardController(OrchardRepository repository,ImportService imports){this.repository=repository;this.imports=imports;}
    private UUID user(Jwt jwt){return UUID.fromString(jwt.getSubject());}
    private boolean admin(Jwt jwt){var roles=jwt.getClaimAsStringList("roles");return roles!=null&&roles.contains("ADMIN");}
    @GetMapping("/api/parcels")
    Map<String,Object> list(@AuthenticationPrincipal Jwt jwt,@RequestParam(defaultValue="0") @Min(0) @Max(1000000) int page,
                            @RequestParam(defaultValue="20") @Min(1) @Max(100) int size){return repository.page(user(jwt),admin(jwt),page,size);}
    @GetMapping("/api/parcels/{id}")
    Map<String,Object> parcel(@AuthenticationPrincipal Jwt jwt,@PathVariable UUID id){return repository.find(id,user(jwt),admin(jwt));}
    @GetMapping("/api/parcels/{id}/observations")
    Map<String,Object> observations(@AuthenticationPrincipal Jwt jwt,@PathVariable UUID id,@RequestParam @Min(2000) @Max(2100) int year){return repository.observations(id,user(jwt),admin(jwt),year);}
    @PostMapping("/api/admin/imports/parcels")
    Progress parcels(@AuthenticationPrincipal Jwt jwt,@Valid @RequestBody Batch<Parcel> batch){return imports.parcels(batch,user(jwt));}
    @PostMapping("/api/admin/imports/observations")
    Progress observations(@AuthenticationPrincipal Jwt jwt,@Valid @RequestBody Batch<Observation> batch){return imports.observations(batch,user(jwt));}
    @PostMapping("/api/admin/imports/{kind}/{key}/complete")
    Progress complete(@PathVariable String kind,@PathVariable @Pattern(regexp="[a-zA-Z0-9_.-]{1,100}") String key){return imports.complete(kind,key);}
    @GetMapping("/api/admin/imports")
    Map<String,Object> status(){return Map.of("items",repository.imports());}
    @GetMapping("/api/admin/parcels")
    Map<String,Object> adminParcels(@RequestParam(defaultValue="0") @Min(0) @Max(1000000) int page,
            @RequestParam(defaultValue="20") @Min(1) @Max(100) int size,
            @RequestParam(defaultValue="") @Size(max=100) String q,
            @RequestParam(required=false) UUID assignedTo) {
        return repository.adminPage(page,size,q,assignedTo);
    }
    @PutMapping("/api/admin/parcels/{id}/access/{userId}") @ResponseStatus(HttpStatus.NO_CONTENT)
    void grant(@AuthenticationPrincipal Jwt jwt,@PathVariable UUID id,@PathVariable UUID userId){imports.access(id,userId,user(jwt),true);}
    @DeleteMapping("/api/admin/parcels/{id}/access/{userId}") @ResponseStatus(HttpStatus.NO_CONTENT)
    void revoke(@AuthenticationPrincipal Jwt jwt,@PathVariable UUID id,@PathVariable UUID userId){imports.access(id,userId,user(jwt),false);}
    @GetMapping("/api/admin/parcels/{id}/access")
    Map<String,Object> access(@AuthenticationPrincipal Jwt jwt,@PathVariable UUID id){return Map.of("items",repository.accessList(id,user(jwt)));}
}

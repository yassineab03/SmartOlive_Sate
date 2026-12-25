package ma.emsi.olivesmart.analysis;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.validation.annotation.Validated;
import org.springframework.web.bind.annotation.*;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import java.util.UUID;
import static ma.emsi.olivesmart.analysis.ForecastModels.*;

@RestController
@Validated
@RequestMapping("/api/parcels/{parcelId}/forecasts")
class ForecastController {
    private final ForecastService service;
    ForecastController(ForecastService service) { this.service=service; }
    // 200 for both first execution and retry: same logical requestId, same stored result.
    @PostMapping
    Result create(@PathVariable UUID parcelId,@AuthenticationPrincipal Jwt jwt,@Valid @RequestBody Create body) {
        return service.create(parcelId,UUID.fromString(jwt.getSubject()),jwt.getTokenValue(),body);
    }
    @GetMapping
    Page page(@PathVariable UUID parcelId,@AuthenticationPrincipal Jwt jwt,
              @RequestParam(defaultValue="0") @Min(0) @Max(1000000) int page,
              @RequestParam(defaultValue="20") @Min(1) @Max(100) int size) {
        return service.page(parcelId,jwt.getTokenValue(),page,size);
    }
    @GetMapping("/{forecastId}")
    Result get(@PathVariable UUID parcelId,@PathVariable UUID forecastId,@AuthenticationPrincipal Jwt jwt) {
        return service.get(parcelId,forecastId,jwt.getTokenValue());
    }
}

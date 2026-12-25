package ma.emsi.olivesmart.analysis;

import jakarta.validation.constraints.*;
import java.time.*;
import java.util.*;

class ForecastModels {
    record Create(@NotNull UUID requestId, @NotNull @Pattern(regexp="20[0-9]{2}-(0[1-9]|1[0-2])") String targetMonth) {}
    record Result(UUID id, UUID parcelId, UUID requestedBy, UUID requestId, Instant createdAt,
                  String targetMonth, double predictedNdvi, String modelVersion, String preprocessingVersion,
                  int horizonMonths, List<Map<String,Object>> inputObservations,
                  List<Map<String,Object>> inputProvenance, List<String> warnings) {}
    record Page(List<Result> items, int page, int size, long totalElements, long totalPages) {}
}

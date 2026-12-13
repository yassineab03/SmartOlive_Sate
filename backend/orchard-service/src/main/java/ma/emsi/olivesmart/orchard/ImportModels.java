package ma.emsi.olivesmart.orchard;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.time.Instant;
import java.util.*;

final class ImportModels {
    record Parcel(@NotBlank @Size(max=160) String sourceId,@NotBlank @Size(max=160) String name,
                  @NotBlank @Size(max=100) String region,@NotBlank @Size(max=80) String crop,
                  @Positive Double areaHa,@NotNull Map<String,Object> geometry,@NotNull Map<String,Object> metadata) {}
    record Observation(@NotBlank @Size(max=160) String sourceId,@Pattern(regexp="[0-9]{4}-[0-9]{2}") @NotNull String month,
                       @NotNull Boolean accepted,@NotBlank @Size(max=100) String status,
                       @DecimalMin("-1") @DecimalMax("1") Double ndvi,Double savi,Double red,Double nir,
                       @DecimalMin("0") @DecimalMax("1") Double validFraction,Instant acquisitionDate,
                       @Size(max=100) String provider,@NotNull Map<String,Object> metadata) {}
    record Batch<T>(@NotBlank @Pattern(regexp="[a-zA-Z0-9_.-]{1,100}") String datasetKey,
                    @NotBlank @Pattern(regexp="[a-zA-Z0-9_.-]{1,200}") String fileName,
                    @NotNull @Pattern(regexp="[a-f0-9]{64}") String sha256,
                    @Min(1) @Max(1000000) int expectedRows,
                    @NotEmpty @Size(max=500) List<@NotNull @Valid T> items) {}
    record Source(UUID id,String kind,String key,String file,String sha,int expected,String status) {}
    record Progress(UUID id,String kind,String datasetKey,String fileName,String sha256,int expectedRows,long importedRows,String status) {}
}

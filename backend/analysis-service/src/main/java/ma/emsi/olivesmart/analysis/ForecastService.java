package ma.emsi.olivesmart.analysis;

import org.springframework.stereotype.Service;
import tools.jackson.databind.*;
import java.time.*;
import java.util.*;
import static ma.emsi.olivesmart.analysis.ForecastModels.*;

@Service
class ForecastService {
    private final ForecastRepository repository; private final Upstreams upstream; private final ObjectMapper json;
    ForecastService(ForecastRepository repository,Upstreams upstream,ObjectMapper json) {
        this.repository=repository;this.upstream=upstream;this.json=json;
    }
    Result create(UUID parcel,UUID user,String bearer,Create request) {
        upstream.access(parcel,bearer);
        YearMonth target=YearMonth.parse(request.targetMonth());
        if(target.isAfter(YearMonth.now(ZoneOffset.UTC)) || target.getYear()<2001) throw ApiFailure.invalid();
        var existing=repository.byRequest(user,request.requestId());
        if(existing.isPresent()) {
            Result r=existing.get();
            if(!r.parcelId().equals(parcel) || !r.targetMonth().equals(request.targetMonth())) throw ApiFailure.conflict();
            return r;
        }
        var selection=window(parcel,target,bearer);
        JsonNode response=upstream.predict(Map.of("observations",selection.observations()));
        if(!response.path("target_month").asText().equals(request.targetMonth())
            || !number(response.path("predicted_ndvi")) || !response.path("horizon_months").isInt()
            || response.path("horizon_months").asInt()!=1
            || !text(response.path("model_version"),200) || !text(response.path("preprocessing_version"),200)
            || !response.path("warnings").isArray() || response.path("warnings").size()>100)
            throw ApiFailure.malformed("Inference");
        List<String> warnings=new ArrayList<>();
        for(JsonNode item:response.path("warnings")) {
            if(!text(item,2000)) throw ApiFailure.malformed("Inference"); warnings.add(item.asText());
        }
        // Permission can change while inference is running. Recheck before storage.
        upstream.access(parcel,bearer);
        Result result=new Result(UUID.randomUUID(),parcel,user,request.requestId(),Instant.now(),request.targetMonth(),
            response.path("predicted_ndvi").asDouble(),response.path("model_version").asText(),
            response.path("preprocessing_version").asText(),1,selection.observations(),selection.provenance(),warnings);
        return repository.save(result); // Single INSERT, no transaction held during HTTP calls.
    }
    record Selection(List<Map<String,Object>> observations,List<Map<String,Object>> provenance) {}
    @SuppressWarnings("unchecked")
    Selection window(UUID parcel,YearMonth target,String bearer) {
        Set<Integer> years=new TreeSet<>(); Set<String> months=new LinkedHashSet<>();
        for(int i=6;i>=1;i--) { YearMonth month=target.minusMonths(i); years.add(month.getYear());months.add(month.toString()); }
        Map<String,JsonNode> found=new HashMap<>();
        for(int year:years) for(JsonNode item:upstream.history(parcel,year,bearer)) {
            String month=item.path("month").asText();
            if(months.contains(month) && found.putIfAbsent(month,item)!=null) throw ApiFailure.insufficient();
        }
        List<Map<String,Object>> observations=new ArrayList<>(),provenance=new ArrayList<>();
        for(String month:months) {
            JsonNode item=found.get(month);
            if(item==null || !item.path("accepted").isBoolean() || !item.path("accepted").asBoolean()) throw ApiFailure.insufficient();
            for(String field:List.of("ndvi","savi","red","nir")) if(!number(item.path(field))) throw ApiFailure.insufficient();
            double ndvi=item.path("ndvi").asDouble(), red=item.path("red").asDouble(),nir=item.path("nir").asDouble();
            if(ndvi< -1 || ndvi>1 || red<0 || nir<0) throw ApiFailure.insufficient();
            try {
                Instant date=Instant.parse(item.path("acquisitionDate").asText());
                if(date.isBefore(YearMonth.parse(month).atDay(1).atStartOfDay(ZoneOffset.UTC).toInstant())
                    || !date.isBefore(YearMonth.parse(month).plusMonths(1).atDay(1).atStartOfDay(ZoneOffset.UTC).toInstant()))
                    throw ApiFailure.insufficient();
            } catch(java.time.format.DateTimeParseException e) { throw ApiFailure.insufficient(); }
            observations.add(Map.of("month",month,"ndvi",ndvi,"savi",item.path("savi").asDouble(),"red",red,"nir",nir,"accepted",true));
            // Keep exactly the source's available provenance, not credentials or arbitrary upstream fields.
            Map<String,Object> origin=new LinkedHashMap<>(); origin.put("month",month);
            for(String field:List.of("acquisitionDate","provider","source","validFraction","status"))
                origin.put(field,item.path(field).isMissingNode()?null:json.convertValue(item.path(field),Object.class));
            provenance.add(origin);
        }
        return new Selection(observations,provenance);
    }
    private boolean number(JsonNode n) { return n.isNumber() && Double.isFinite(n.asDouble()); }
    private boolean text(JsonNode n,int max) { return n.isTextual() && !n.asText().isBlank() && n.asText().length()<=max; }
    Page page(UUID parcel,String bearer,int page,int size) { upstream.access(parcel,bearer);return repository.page(parcel,page,size); }
    Result get(UUID parcel,UUID id,String bearer) { upstream.access(parcel,bearer);return repository.find(parcel,id); }
}

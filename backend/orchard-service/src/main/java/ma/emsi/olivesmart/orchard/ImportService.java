package ma.emsi.olivesmart.orchard;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.time.YearMonth;
import java.util.*;
import static ma.emsi.olivesmart.orchard.ImportModels.*;

@Service
class ImportService {
    private final OrchardRepository repository;
    ImportService(OrchardRepository repository){this.repository=repository;}
    @Transactional public Progress parcels(Batch<Parcel> batch,UUID actor) {
        Source source=repository.source("PARCELS",batch,actor);
        for(Parcel p:batch.items()) {
            GeometryValidation.validate(p.geometry());finite(p.areaHa());metadata(p.metadata());repository.insertParcel(source,p);
        }
        return check(source);
    }
    @Transactional public Progress observations(Batch<Observation> batch,UUID actor) {
        Source source=repository.source("OBSERVATIONS",batch,actor);
        for(Observation o:batch.items()) {
            try { YearMonth m=YearMonth.parse(o.month());if(m.getYear()<2000||m.getYear()>2100)throw ApiFailure.invalid("Invalid observation year"); }
            catch(java.time.DateTimeException invalid){throw ApiFailure.invalid("Invalid observation month");}
            finite(o.ndvi(),o.savi(),o.red(),o.nir(),o.validFraction());metadata(o.metadata());
            if(o.accepted() && (o.ndvi()==null||o.savi()==null||o.red()==null||o.nir()==null||o.acquisitionDate()==null))throw ApiFailure.invalid("Accepted observation requires measurements and acquisition date");
            if(!o.accepted() && (o.ndvi()!=null||o.savi()!=null||o.red()!=null||o.nir()!=null))throw ApiFailure.invalid("Missing observations cannot contain invented measurements");
            if(o.acquisitionDate()!=null && !YearMonth.from(o.acquisitionDate().atZone(java.time.ZoneOffset.UTC)).equals(YearMonth.parse(o.month())))throw ApiFailure.invalid("Acquisition date must match observation month");
            repository.insertObservation(source,o);
        }
        return check(source);
    }
    private Progress check(Source s) { var p=repository.progress(s);if(p.importedRows()>s.expected())throw ApiFailure.conflict();return p; }
    private void metadata(Map<String,Object> m) { if(repository.canonical(m).length()>32768)throw ApiFailure.invalid("Metadata too large"); }
    private void finite(Double...values) { for(Double value:values)if(value!=null&&!Double.isFinite(value))throw ApiFailure.invalid("Non-finite measurement"); }
    @Transactional public Progress complete(String kind,String key) {
        if(!Set.of("PARCELS","OBSERVATIONS").contains(kind))throw ApiFailure.invalid("Unknown import kind");return repository.complete(kind,key);
    }
    @Transactional public void access(UUID parcel,UUID user,UUID actor,boolean grant) {repository.access(parcel,user,actor,grant);}
}

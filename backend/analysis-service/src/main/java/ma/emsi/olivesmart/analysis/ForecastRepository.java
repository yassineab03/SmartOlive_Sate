package ma.emsi.olivesmart.analysis;

import org.springframework.stereotype.Repository;
import org.springframework.jdbc.core.JdbcTemplate;
import tools.jackson.databind.ObjectMapper;
import java.sql.*;
import java.time.*;
import java.util.*;
import static ma.emsi.olivesmart.analysis.ForecastModels.*;

@Repository
class ForecastRepository {
    private final JdbcTemplate jdbc; private final ObjectMapper json;
    ForecastRepository(JdbcTemplate jdbc,ObjectMapper json) { this.jdbc=jdbc;this.json=json; }
    Optional<Result> byRequest(UUID user,UUID request) {
        return jdbc.query("SELECT * FROM analysis_forecasts WHERE requested_by=? AND request_id=?",this::map,user,request).stream().findFirst();
    }
    Result find(UUID parcel,UUID id) {
        return jdbc.query("SELECT * FROM analysis_forecasts WHERE parcel_id=? AND id=?",this::map,parcel,id)
            .stream().findFirst().orElseThrow(ApiFailure::missing);
    }
    Page page(UUID parcel,int page,int size) {
        long count=jdbc.queryForObject("SELECT COUNT(*) FROM analysis_forecasts WHERE parcel_id=?",Long.class,parcel);
        var items=jdbc.query("SELECT * FROM analysis_forecasts WHERE parcel_id=? ORDER BY created_at DESC,id DESC LIMIT ? OFFSET ?",
            this::map,parcel,size,(long)page*size);
        return new Page(items,page,size,count,(count+size-1)/size);
    }
    Result save(Result r) {
        jdbc.update("""
            INSERT INTO analysis_forecasts(id,parcel_id,requested_by,request_id,created_at,target_month,
            predicted_ndvi,model_version,preprocessing_version,horizon_months,input_observations,input_provenance,warnings)
            VALUES (?,?,?,?,?,?,?,?,?,?,?::jsonb,?::jsonb,?::jsonb)
            ON CONFLICT(requested_by,request_id) DO NOTHING
            """,r.id(),r.parcelId(),r.requestedBy(),r.requestId(),Timestamp.from(r.createdAt()),
            java.sql.Date.valueOf(YearMonth.parse(r.targetMonth()).atDay(1)),r.predictedNdvi(),r.modelVersion(),
            r.preprocessingVersion(),r.horizonMonths(),json.writeValueAsString(r.inputObservations()),
            json.writeValueAsString(r.inputProvenance()),json.writeValueAsString(r.warnings()));
        Result stored=byRequest(r.requestedBy(),r.requestId()).orElseThrow();
        if(!stored.parcelId().equals(r.parcelId()) || !stored.targetMonth().equals(r.targetMonth())) throw ApiFailure.conflict();
        return stored;
    }
    @SuppressWarnings("unchecked")
    private Result map(ResultSet r,int index) throws SQLException {
        return new Result(r.getObject("id",UUID.class),r.getObject("parcel_id",UUID.class),
            r.getObject("requested_by",UUID.class),r.getObject("request_id",UUID.class),
            r.getTimestamp("created_at").toInstant(),r.getDate("target_month").toLocalDate().toString().substring(0,7),
            r.getDouble("predicted_ndvi"),r.getString("model_version"),r.getString("preprocessing_version"),r.getInt("horizon_months"),
            json.readValue(r.getString("input_observations"),List.class),json.readValue(r.getString("input_provenance"),List.class),
            json.readValue(r.getString("warnings"),List.class));
    }
}

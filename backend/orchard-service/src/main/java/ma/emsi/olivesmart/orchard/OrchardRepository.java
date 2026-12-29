package ma.emsi.olivesmart.orchard;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;
import tools.jackson.databind.ObjectMapper;
import java.sql.*;
import java.time.*;
import java.util.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import static ma.emsi.olivesmart.orchard.ImportModels.*;

@Repository
class OrchardRepository {
    private final JdbcTemplate jdbc; private final ObjectMapper json;
    OrchardRepository(JdbcTemplate jdbc,ObjectMapper json) { this.jdbc=jdbc;this.json=json; }
    private static final String VISIBLE=" FROM orchard_parcels p JOIN orchard_sources s ON s.id=p.source WHERE s.status='COMPLETE' AND (? OR EXISTS (SELECT 1 FROM orchard_parcel_access a WHERE a.parcel_id=p.id AND a.user_id=?))";
    private static final String SELECT="SELECT p.*,s.dataset_key,s.file_name,s.sha256,ST_AsGeoJSON(p.geometry) AS geojson,ARRAY(SELECT DISTINCT EXTRACT(YEAR FROM o.observation_month)::int FROM orchard_observations o JOIN orchard_sources os ON os.id=o.source WHERE o.parcel_id=p.id AND o.accepted AND os.status='COMPLETE' ORDER BY 1) AS years";
    Map<String,Object> page(UUID user,boolean admin,int page,int size) {
        Long count=jdbc.queryForObject("SELECT COUNT(*)"+VISIBLE,Long.class,admin,user);
        var items=jdbc.query(SELECT+VISIBLE+" ORDER BY p.source_id,p.id LIMIT ? OFFSET ?",this::parcel,admin,user,size,(long)page*size);
        return Map.of("items",items,"page",page,"size",size,"totalElements",count,"totalPages",(count+size-1)/size);
    }
    Map<String,Object> adminPage(int page,int size,String query,UUID assignedTo) {
        String needle=query.strip().toLowerCase(Locale.ROOT).replace("!","!!").replace("%","!%").replace("_","!_");
        String filter=" FROM orchard_parcels p JOIN orchard_sources s ON s.id=p.source WHERE s.status='COMPLETE' AND (LOWER(p.name) LIKE ? ESCAPE '!' OR LOWER(p.region) LIKE ? ESCAPE '!' OR LOWER(p.source_id) LIKE ? ESCAPE '!')";
        var args=new ArrayList<Object>();for(int n=0;n<3;n++)args.add("%"+needle+"%");
        if(assignedTo!=null){filter+=" AND EXISTS (SELECT 1 FROM orchard_parcel_access a WHERE a.parcel_id=p.id AND a.user_id=?)";args.add(assignedTo);}
        Long total=jdbc.queryForObject("SELECT COUNT(*)"+filter,Long.class,args.toArray());
        args.add(size);args.add((long)page*size);
        var items=jdbc.query("SELECT p.id,p.name,p.region,p.source_id"+filter+" ORDER BY p.source_id,p.id LIMIT ? OFFSET ?",(rs,row) ->
                Map.of("id",rs.getObject("id",UUID.class),"name",rs.getString("name"),"region",rs.getString("region"),"sourceId",rs.getString("source_id")),args.toArray());
        return Map.of("items",items,"page",page,"size",size,"totalElements",total,"totalPages",(total+size-1)/size);
    }
    Map<String,Object> find(UUID id,UUID user,boolean admin) {
        return jdbc.query(SELECT+VISIBLE+" AND p.id=?",this::parcel,admin,user,id).stream().findFirst().orElseThrow(ApiFailure::notFound);
    }
    private Map<String,Object> parcel(ResultSet rs,int row) throws SQLException {
        Map<String,Object> out=new LinkedHashMap<>();
        out.put("id",rs.getObject("id",UUID.class));out.put("sourceId",rs.getString("source_id"));
        out.put("name",rs.getString("name"));out.put("region",rs.getString("region"));out.put("crop",rs.getString("crop"));
        out.put("farmId",rs.getObject("farm_id"));out.put("areaHa",rs.getObject("area_ha",Double.class));
        out.put("geometry",json.readValue(rs.getString("geojson"),Map.class));
        out.put("availableYears",Arrays.asList((Integer[])rs.getArray("years").getArray()));out.put("source",sourceInfo(rs));return out;
    }
    private Map<String,Object> sourceInfo(ResultSet rs) throws SQLException {
        return Map.of("datasetKey",rs.getString("dataset_key"),"fileName",rs.getString("file_name"),"sha256",rs.getString("sha256"));
    }
    Map<String,Object> observations(UUID id,UUID user,boolean admin,int year) {
        find(id,user,admin); // Same visibility check for detail and history, including an empty year.
        var items=jdbc.query("SELECT o.*,s.dataset_key,s.file_name,s.sha256 FROM orchard_observations o JOIN orchard_sources s ON s.id=o.source WHERE s.status='COMPLETE' AND o.parcel_id=? AND o.observation_month>=? AND o.observation_month<? ORDER BY o.observation_month",(rs,row)-> {
            Map<String,Object> out=new LinkedHashMap<>();out.put("month",rs.getDate("observation_month").toLocalDate().toString().substring(0,7));
            out.put("accepted",rs.getBoolean("accepted"));out.put("status",rs.getString("status"));
            for(String field:List.of("ndvi","savi","red","nir"))out.put(field,rs.getObject(field,Double.class));
            out.put("validFraction",rs.getObject("valid_fraction",Double.class));var date=rs.getTimestamp("acquisition_date");
            out.put("acquisitionDate",date==null?null:date.toInstant());out.put("provider",rs.getString("provider"));out.put("source",sourceInfo(rs));return out;
        },id,java.sql.Date.valueOf(LocalDate.of(year,1,1)),java.sql.Date.valueOf(LocalDate.of(year+1,1,1)));
        return Map.of("parcelId",id,"year",year,"items",items,"validCount",items.stream().filter(item->Boolean.TRUE.equals(item.get("accepted"))).count());
    }
    Source source(String kind,Batch<?> batch,UUID actor) {
        jdbc.update("INSERT INTO orchard_sources(id,kind,dataset_key,file_name,sha256,expected_rows,imported_by) VALUES (?,?,?,?,?,?,?) ON CONFLICT(kind,dataset_key) DO NOTHING",UUID.randomUUID(),kind,batch.datasetKey(),batch.fileName(),batch.sha256(),batch.expectedRows(),actor);
        Source s=lockSource(kind,batch.datasetKey());
        if(!s.sha().equals(batch.sha256())||!s.file().equals(batch.fileName())||s.expected()!=batch.expectedRows())throw ApiFailure.conflict();return s;
    }
    Source lockSource(String kind,String key) {
        return jdbc.query("SELECT * FROM orchard_sources WHERE kind=? AND dataset_key=? FOR UPDATE",(rs,row)->new Source(rs.getObject("id",UUID.class),rs.getString("kind"),rs.getString("dataset_key"),rs.getString("file_name"),rs.getString("sha256"),rs.getInt("expected_rows"),rs.getString("status")),kind,key)
                .stream().findFirst().orElseThrow(()->new ApiFailure(404,"source_not_found","Import source not found"));
    }
    String canonical(Object value) { return json.writeValueAsString(sorted(json.convertValue(value,Object.class))); }
    private Object sorted(Object object) {
        if(object instanceof Map<?,?> map) { var out=new TreeMap<String,Object>();map.forEach((k,v)->out.put(k.toString(),sorted(v)));return out; }
        if(object instanceof List<?> list)return list.stream().map(this::sorted).toList();return object;
    }
    private String hash(Object value) {
        try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(canonical(value).getBytes(StandardCharsets.UTF_8)));}
        catch(java.security.NoSuchAlgorithmException impossible){throw new IllegalStateException(impossible);}
    }
    void insertParcel(Source s,Parcel p) {
        String hash=hash(p);UUID id=UUID.nameUUIDFromBytes(("olivesmart:parcel:"+p.sourceId()).getBytes(StandardCharsets.UTF_8));
        int created=jdbc.update("INSERT INTO orchard_parcels(id,source_id,name,region,crop,area_ha,geometry,metadata,source,content_hash) VALUES (?,?,?,?,?,?,ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(?),4326)),?::jsonb,?,?) ON CONFLICT(source_id) DO NOTHING",id,p.sourceId(),p.name(),p.region(),p.crop(),p.areaHa(),canonical(p.geometry()),canonical(p.metadata()),s.id(),hash);
        if(created>0 && s.status().equals("COMPLETE"))throw ApiFailure.conflict();
        String stored=jdbc.queryForObject("SELECT content_hash FROM orchard_parcels WHERE source_id=?",String.class,p.sourceId());
        if(!hash.equals(stored))throw ApiFailure.conflict();
    }
    void insertObservation(Source s,Observation o) {
        var ids=jdbc.query("SELECT p.id FROM orchard_parcels p JOIN orchard_sources s ON p.source=s.id WHERE p.source_id=? AND s.status='COMPLETE'",(rs,row)->rs.getObject(1,UUID.class),o.sourceId());
        if(ids.isEmpty())throw ApiFailure.invalid("Observation references an unknown or unfinished parcel");
        String hash=hash(o);java.sql.Date month=java.sql.Date.valueOf(YearMonth.parse(o.month()).atDay(1));
        int created=jdbc.update("INSERT INTO orchard_observations(parcel_id,observation_month,accepted,status,ndvi,savi,red,nir,valid_fraction,acquisition_date,provider,metadata,source,content_hash) VALUES (?,?,?,?,?,?,?,?,?,?,?,?::jsonb,?,?) ON CONFLICT(parcel_id,observation_month) DO NOTHING",ids.getFirst(),month,o.accepted(),o.status(),o.ndvi(),o.savi(),o.red(),o.nir(),o.validFraction(),o.acquisitionDate()==null?null:Timestamp.from(o.acquisitionDate()),o.provider(),canonical(o.metadata()),s.id(),hash);
        if(created>0 && s.status().equals("COMPLETE"))throw ApiFailure.conflict();
        String stored=jdbc.queryForObject("SELECT content_hash FROM orchard_observations WHERE parcel_id=? AND observation_month=?",String.class,ids.getFirst(),month);
        if(!hash.equals(stored))throw ApiFailure.conflict();
    }
    Progress progress(Source s) {
        String table=s.kind().equals("PARCELS")?"orchard_parcels":"orchard_observations";
        long count=jdbc.queryForObject("SELECT COUNT(*) FROM "+table+" WHERE source=?",Long.class,s.id());
        return new Progress(s.id(),s.kind(),s.key(),s.file(),s.sha(),s.expected(),count,s.status());
    }
    Progress complete(String kind,String key) {
        Source s=lockSource(kind,key);var progress=progress(s);
        if(progress.importedRows()!=s.expected())throw new ApiFailure(409,"incomplete_import","Imported row count does not match expectedRows");
        jdbc.update("UPDATE orchard_sources SET status='COMPLETE',completed_at=COALESCE(completed_at,CURRENT_TIMESTAMP) WHERE id=?",s.id());return progress(lockSource(kind,key));
    }
    List<Progress> imports() {
        return jdbc.query("SELECT * FROM orchard_sources ORDER BY created_at,id",(rs,row)->new Source(rs.getObject("id",UUID.class),rs.getString("kind"),rs.getString("dataset_key"),rs.getString("file_name"),rs.getString("sha256"),rs.getInt("expected_rows"),rs.getString("status"))).stream().map(this::progress).toList();
    }
    void access(UUID parcel,UUID user,UUID actor,boolean grant) {
        find(parcel,actor,true);
        int changed=grant ? jdbc.update("INSERT INTO orchard_parcel_access(parcel_id,user_id,granted_by) VALUES (?,?,?) ON CONFLICT DO NOTHING",parcel,user,actor)
                : jdbc.update("DELETE FROM orchard_parcel_access WHERE parcel_id=? AND user_id=?",parcel,user);
        if(changed>0)jdbc.update("INSERT INTO orchard_access_audit(id,parcel_id,user_id,actor_id,action) VALUES (?,?,?,?,?)",UUID.randomUUID(),parcel,user,actor,grant?"GRANTED":"REVOKED");
    }
    List<Map<String,Object>> accessList(UUID parcel,UUID actor) {
        find(parcel,actor,true);
        return jdbc.query("SELECT user_id,granted_by,granted_at FROM orchard_parcel_access WHERE parcel_id=? ORDER BY user_id",(rs,row)->Map.of("userId",rs.getObject("user_id",UUID.class),"grantedBy",rs.getObject("granted_by",UUID.class),"grantedAt",rs.getTimestamp("granted_at").toInstant()),parcel);
    }
}

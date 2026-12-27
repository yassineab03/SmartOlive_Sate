package ma.emsi.olivesmart.analysis;

import com.sun.net.httpserver.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import tools.jackson.databind.ObjectMapper;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.time.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import static org.assertj.core.api.Assertions.*;
import static org.mockito.Mockito.*;
import static ma.emsi.olivesmart.analysis.ForecastModels.*;

class ForecastServiceTest {
    HttpServer server; ExecutorService executor;
    final ObjectMapper json=new ObjectMapper();
    final UUID parcel=UUID.randomUUID(), user=UUID.randomUUID();
    volatile String mode="ok";
    volatile boolean denied=false;
    AtomicInteger predictions=new AtomicInteger(), histories=new AtomicInteger();
    ForecastRepository repository; ForecastService service;
    final Map<String,Result> stored=new ConcurrentHashMap<>();
    volatile Map<?,?> predictionBody;
    @BeforeEach void setup() throws Exception {
        server=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);
        executor=Executors.newVirtualThreadPerTaskExecutor();server.setExecutor(executor);
        server.createContext("/",this::serve);server.start();
        repository=mock(ForecastRepository.class);
        when(repository.byRequest(any(),any())).thenAnswer(i->Optional.ofNullable(stored.get(i.getArgument(0)+":"+i.getArgument(1))));
        when(repository.save(any())).thenAnswer(i->{ Result r=i.getArgument(0); stored.putIfAbsent(r.requestedBy()+":"+r.requestId(),r);return stored.get(r.requestedBy()+":"+r.requestId()); });
        String url="http://127.0.0.1:"+server.getAddress().getPort();
        // Normal requests need headroom under coverage instrumentation and parallel CI.
        // Only the dedicated timeout cases below use a deliberately short deadline.
        service=new ForecastService(repository,new Upstreams(json,url,url,1000,5000),json);
    }
    @AfterEach void close() {server.stop(0);executor.shutdownNow();}
    void response(HttpExchange ex,int status,Object body) throws java.io.IOException {
        byte[] bytes=json.writeValueAsString(body).getBytes(StandardCharsets.UTF_8);
        ex.getResponseHeaders().set("Content-Type","application/json");ex.sendResponseHeaders(status,bytes.length);
        ex.getResponseBody().write(bytes);ex.close();
    }
    @SuppressWarnings("unchecked")
    void serve(HttpExchange ex) throws java.io.IOException {
        String path=ex.getRequestURI().getPath();
        if(path.equals("/predict")) {
            predictions.incrementAndGet();
            assertThat(ex.getRequestHeaders().getFirst("Authorization")).isNull();
            predictionBody=json.readValue(new String(ex.getRequestBody().readAllBytes(),StandardCharsets.UTF_8),Map.class);
            if(mode.equals("inference_down")) {response(ex,503,Map.of());return;}
            if(mode.equals("inference_timeout")) {try{Thread.sleep(500);}catch(InterruptedException e){Thread.currentThread().interrupt();}}
            if(mode.equals("revoke_during_prediction")) denied=true;
            Map<String,Object> result=new HashMap<>(Map.of("target_month","2025-02","predicted_ndvi",.42,
                "model_version","test-model","preprocessing_version","test-preprocess","horizon_months",1,"warnings",List.of("test warning")));
            if(mode.equals("wrong_target")) result.put("target_month","2025-03");
            if(mode.equals("wrong_horizon")) result.put("horizon_months",2);
            if(mode.equals("missing_version")) result.remove("model_version");
            if(mode.equals("string_prediction")) result.put("predicted_ndvi","0.4");
            if(mode.equals("missing_warnings")) result.remove("warnings");
            response(ex,200,result);return;
        }
        assertThat(ex.getRequestHeaders().getFirst("Authorization")).isEqualTo("Bearer test-token");
        if(denied) {response(ex,404,Map.of());return;}
        if(mode.equals("orchard_down")) {response(ex,503,Map.of());return;}
        if(mode.equals("orchard_timeout")) {try{Thread.sleep(500);}catch(InterruptedException e){Thread.currentThread().interrupt();}}
        if(!path.endsWith("/observations")) {response(ex,200,Map.of("id",parcel.toString()));return;}
        histories.incrementAndGet();int year=Integer.parseInt(ex.getRequestURI().getQuery().substring(5));
        List<Map<String,Object>> items=new ArrayList<>();
        for(YearMonth m=YearMonth.of(2024,8);!m.isAfter(YearMonth.of(2025,1));m=m.plusMonths(1)) {
            if(m.getYear()!=year)continue;
            if(mode.equals("missing_month") && m.getMonthValue()==10) continue;
            Map<String,Object> item=new HashMap<>(Map.of("month",m.toString(),"accepted",true,"ndvi",.5,"savi",.3,
                "red",.1,"nir",.3,"acquisitionDate",m.atDay(15)+"T12:00:00Z","provider","test",
                "source",Map.of("datasetKey","fixture","sha256","a".repeat(64))));
            if(m.getMonthValue()==10) {
                if(mode.equals("rejected"))item.put("accepted",false);
                if(mode.equals("null_value"))item.put("ndvi",null);
                if(mode.equals("string_value"))item.put("savi","0.3");
                if(mode.equals("bad_ndvi"))item.put("ndvi",1.5);
                if(mode.equals("bad_red"))item.put("red",-.1);
                if(mode.equals("missing_acquisition"))item.remove("acquisitionDate");
                if(mode.equals("future_acquisition"))item.put("acquisitionDate","2025-02-01T00:00:00Z");
                if(mode.equals("duplicate"))items.add(new HashMap<>(item));
            }
            items.add(item);
        }
        response(ex,200,Map.of("parcelId",parcel.toString(),"year",year,"items",items));
    }
    Create request() {return new Create(UUID.randomUUID(),"2025-02");}
    @Test void validCrossYearWindowStoresExactInputsAndProvenance() {
        Result r=service.create(parcel,user,"test-token",request());
        assertThat(histories.get()).isEqualTo(2);
        assertThat(r.inputObservations()).hasSize(6);
        assertThat(r.inputObservations().getFirst().get("month")).isEqualTo("2024-08");
        assertThat(r.inputObservations().getLast().get("month")).isEqualTo("2025-01");
        assertThat(r.inputProvenance()).hasSize(6);
        assertThat(r.predictedNdvi()).isEqualTo(.42);
        assertThat(r.requestedBy()).isEqualTo(user);
        assertThat(predictionBody.containsKey("observations")).isTrue();
        assertThat(r.inputObservations().getFirst()).doesNotContainKey("month_sin");
    }
    @Test void retryReturnsStoredResultWithoutAnotherInference() {
        Create request=request();Result first=service.create(parcel,user,"test-token",request);
        Result retry=service.create(parcel,user,"test-token",request);
        assertThat(retry.id()).isEqualTo(first.id());assertThat(predictions.get()).isEqualTo(1);
    }
    @Test void changedTargetWithSameKeyIsConflict() {
        Create req=request();service.create(parcel,user,"test-token",req);
        assertThatThrownBy(()->service.create(parcel,user,"test-token",new Create(req.requestId(),"2025-03")))
            .isInstanceOfSatisfying(ApiFailure.class,e->assertThat(e.status).isEqualTo(409));
    }
    @Test void distinctRequestIdsPreserveTwoCalculations() {
        service.create(parcel,user,"test-token",request());service.create(parcel,user,"test-token",request());
        assertThat(stored).hasSize(2);
    }
    @Test void concurrentIdenticalRequestsReturnOneStoredIdentity() throws Exception {
        Create req=request();
        try(var pool=Executors.newVirtualThreadPerTaskExecutor()) {
            var a=pool.submit(()->service.create(parcel,user,"test-token",req));
            var b=pool.submit(()->service.create(parcel,user,"test-token",req));
            assertThat(a.get().id()).isEqualTo(b.get().id());assertThat(stored).hasSize(1);
        }
    }
    @ParameterizedTest @ValueSource(strings={"missing_month","rejected","null_value","string_value","bad_ndvi","bad_red","duplicate","missing_acquisition","future_acquisition"})
    void insufficientObservationsNeverInvokeInference(String invalid) {
        mode=invalid;
        assertThatThrownBy(()->service.create(parcel,user,"test-token",request()))
            .isInstanceOfSatisfying(ApiFailure.class,e->assertThat(e.status).isEqualTo(422));
        assertThat(predictions.get()).isZero();assertThat(stored).isEmpty();
    }
    @ParameterizedTest @ValueSource(strings={"wrong_target","wrong_horizon","missing_version","string_prediction","missing_warnings"})
    void inconsistentInferenceIsNotStored(String invalid) {
        mode=invalid;
        assertThatThrownBy(()->service.create(parcel,user,"test-token",request()))
            .isInstanceOfSatisfying(ApiFailure.class,e->assertThat(e.status).isEqualTo(502));
        assertThat(stored).isEmpty();
    }
    @ParameterizedTest @ValueSource(strings={"orchard_down","inference_down","orchard_timeout","inference_timeout"})
    void unavailableUpstreamIsNotStored(String invalid) {
        mode=invalid;
        if(invalid.endsWith("_timeout")) {
            String url="http://127.0.0.1:"+server.getAddress().getPort();
            service=new ForecastService(repository,new Upstreams(json,url,url,1000,150),json);
        }
        assertThatThrownBy(()->service.create(parcel,user,"test-token",request()))
            .isInstanceOfSatisfying(ApiFailure.class,e->assertThat(e.status).isEqualTo(503));
        assertThat(stored).isEmpty();
    }
    @Test void revocationDuringInferencePreventsStorage() {
        mode="revoke_during_prediction";
        assertThatThrownBy(()->service.create(parcel,user,"test-token",request()))
            .isInstanceOfSatisfying(ApiFailure.class,e->assertThat(e.status).isEqualTo(404));
        assertThat(stored).isEmpty();
    }
    @Test void revocationHidesStoredResultAndPageAndRetry() {
        Create req=request();Result r=service.create(parcel,user,"test-token",req);denied=true;
        assertThatThrownBy(()->service.get(parcel,r.id(),"test-token")).isInstanceOf(ApiFailure.class);
        assertThatThrownBy(()->service.page(parcel,"test-token",0,20)).isInstanceOf(ApiFailure.class);
        assertThatThrownBy(()->service.create(parcel,user,"test-token",req)).isInstanceOf(ApiFailure.class);
        verify(repository,never()).page(any(),anyInt(),anyInt());verify(repository,never()).find(any(),any());
    }
    @Test void readsDoNotTriggerInference() {
        when(repository.page(parcel,0,20)).thenReturn(new Page(List.of(),0,20,0,0));
        assertThat(service.page(parcel,"test-token",0,20).totalElements()).isZero();
        service.get(parcel,UUID.randomUUID(),"test-token");
        assertThat(predictions.get()).isZero();assertThat(histories.get()).isZero();
    }
}

package ma.emsi.olivesmart.analysis;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;
import tools.jackson.databind.*;
import java.net.*;
import java.net.http.*;
import java.time.Duration;
import java.io.IOException;
import java.util.*;

@Component
class Upstreams {
    private final URI orchard, inference;
    private final HttpClient client;
    private final ObjectMapper json;
    private final Duration timeout;
    Upstreams(ObjectMapper json, @Value("${app.orchard-url}") String orchard,
              @Value("${app.inference-url}") String inference,
              @Value("${app.connect-timeout-ms:3000}") int connect,
              @Value("${app.response-timeout-ms:15000}") int response) {
        this.json=json; this.orchard=origin(orchard); this.inference=origin(inference);
        if(connect<1 || response<1) throw new IllegalArgumentException("Positive HTTP timeouts required");
        this.timeout=Duration.ofMillis(response);
        this.client=HttpClient.newBuilder().connectTimeout(Duration.ofMillis(connect))
                .followRedirects(HttpClient.Redirect.NEVER).build();
    }
    private URI origin(String value) {
        URI u=URI.create(value);
        if(!Set.of("http","https").contains(u.getScheme()) || u.getHost()==null || u.getUserInfo()!=null
            || u.getQuery()!=null || u.getFragment()!=null || !(u.getPath().isEmpty() || u.getPath().equals("/")))
            throw new IllegalArgumentException("Upstream must be an HTTP origin without credentials or path");
        return u;
    }
    JsonNode call(boolean isOrchard, String path, String bearer, Object body) {
        String name=isOrchard?"Orchard":"Inference";
        var builder=HttpRequest.newBuilder((isOrchard?orchard:inference).resolve(path))
                .timeout(timeout).header("Accept","application/json");
        if(isOrchard) builder.header("Authorization","Bearer "+bearer);
        if(body==null) builder.GET();
        else builder.header("Content-Type","application/json").POST(HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body)));
        HttpResponse<String> response;
        try { response=client.send(builder.build(),HttpResponse.BodyHandlers.ofString()); }
        catch(InterruptedException e) { Thread.currentThread().interrupt(); throw ApiFailure.unavailable(name); }
        catch(IOException e) { throw ApiFailure.unavailable(name); }
        int status=response.statusCode();
        if(isOrchard && status==404) throw ApiFailure.missing();
        if(isOrchard && status==401) throw new ApiFailure(401,"unauthorized","Session expired or invalid");
        if(isOrchard && status==403) throw ApiFailure.missing();
        if(status>=500) throw ApiFailure.unavailable(name);
        if(status!=200) throw ApiFailure.malformed(name);
        try { return json.readTree(response.body()); }
        catch(Exception e) { throw ApiFailure.malformed(name); }
    }
    void access(UUID parcel, String bearer) {
        JsonNode result=call(true,"/api/parcels/"+parcel,bearer,null);
        if(!result.path("id").asText().equals(parcel.toString())) throw ApiFailure.malformed("Orchard");
    }
    JsonNode history(UUID parcel, int year, String bearer) {
        JsonNode result=call(true,"/api/parcels/"+parcel+"/observations?year="+year,bearer,null);
        if(!result.path("parcelId").asText().equals(parcel.toString()) || !result.path("year").isInt()
            || result.path("year").asInt()!=year || !result.path("items").isArray()) throw ApiFailure.malformed("Orchard");
        return result.path("items");
    }
    JsonNode predict(Object body) { return call(false,"/predict",null,body); }
}

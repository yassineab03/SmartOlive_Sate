package ma.emsi.olivesmart.auth;

import org.springframework.stereotype.Component;
import java.time.Clock;
import java.time.Instant;
import java.util.concurrent.ConcurrentHashMap;

@Component
class LoginRateLimiter {
    private record Window(Instant until, int count) {}
    private final ConcurrentHashMap<String,Window> windows=new ConcurrentHashMap<>();
    private final AuthProperties properties;
    private final Clock clock;
    LoginRateLimiter(AuthProperties properties,Clock clock) { this.properties=properties; this.clock=clock; }
    void check(String email,String remoteAddress) {
        consume("ip:"+remoteAddress,properties.loginIpLimit());
        consume("account:"+TokenService.hash(email),properties.loginAccountLimit());
    }
    private void consume(String key,int limit) {
        Instant now=clock.instant();
        if (windows.size()>=10000) {
            windows.entrySet().removeIf(entry -> !entry.getValue().until().isAfter(now));
            if (!windows.containsKey(key) && windows.size()>=10000) throw limited();
        }
        windows.compute(key,(name,old) -> {
            Window current=old==null || !old.until().isAfter(now) ? new Window(now.plus(properties.loginWindow()),0) : old;
            if (current.count()>=limit) throw limited();
            return new Window(current.until(),current.count()+1);
        });
    }
    private ApiFailure limited() { return new ApiFailure(429,"rate_limited","Too many login attempts; retry later"); }
}

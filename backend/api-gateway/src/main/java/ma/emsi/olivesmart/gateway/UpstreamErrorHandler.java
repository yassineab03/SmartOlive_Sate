package ma.emsi.olivesmart.gateway;

import java.net.SocketException;
import java.net.UnknownHostException;
import java.nio.charset.StandardCharsets;

import org.springframework.core.annotation.Order;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.server.ServerWebExchange;
import org.springframework.web.server.WebExceptionHandler;
import reactor.core.publisher.Mono;
import reactor.netty.http.client.PrematureCloseException;

import static org.springframework.cloud.gateway.support.ServerWebExchangeUtils.GATEWAY_ROUTE_ATTR;

@Component
@Order(-2)
class UpstreamErrorHandler implements WebExceptionHandler {
    @Override
    public Mono<Void> handle(ServerWebExchange exchange, Throwable error) {
        var response = exchange.getResponse();
        if (response.isCommitted() || exchange.getAttribute(GATEWAY_ROUTE_ATTR) == null) {
            return Mono.error(error);
        }

        // Ordinary HTTP responses, including upstream 4xx and 5xx, pass through unchanged.
        HttpStatus status;
        String body;
        if (error instanceof ResponseStatusException failure
                && failure.getStatusCode().equals(HttpStatus.GATEWAY_TIMEOUT)) {
            status = HttpStatus.GATEWAY_TIMEOUT;
            body = "{\"code\":\"gateway_timeout\",\"message\":\"Service response timed out\"}";
        } else if (error instanceof SocketException || error instanceof UnknownHostException
                || error instanceof PrematureCloseException) {
            status = HttpStatus.SERVICE_UNAVAILABLE;
            body = "{\"code\":\"service_unavailable\",\"message\":\"Service unavailable\"}";
        } else {
            return Mono.error(error);
        }

        response.setStatusCode(status);
        response.getHeaders().setContentType(MediaType.APPLICATION_JSON);
        response.getHeaders().setCacheControl("no-store");
        return response.writeWith(Mono.just(response.bufferFactory().wrap(body.getBytes(StandardCharsets.UTF_8))));
    }
}

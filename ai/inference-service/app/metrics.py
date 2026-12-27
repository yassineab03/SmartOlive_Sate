"""Bounded HTTP labels and prediction timing; no parcel, user or input values."""
from time import perf_counter

from prometheus_client import CollectorRegistry, Counter, Histogram, GCCollector, PlatformCollector, ProcessCollector


class Metrics:
    def __init__(self):
        self.registry = CollectorRegistry()
        GCCollector(registry=self.registry)
        PlatformCollector(registry=self.registry)
        ProcessCollector(registry=self.registry)
        self.requests = Counter('olivesmart_http_requests_total', 'Completed HTTP requests',
                                ['method', 'route', 'status'], registry=self.registry)
        self.latency = Histogram('olivesmart_http_request_duration_seconds', 'HTTP request duration',
                                 ['method', 'route'], registry=self.registry)
        self.predictions = Counter('olivesmart_inference_total', 'Prediction calls', ['result'], registry=self.registry)
        self.prediction_time = Histogram('olivesmart_inference_duration_seconds', 'GRU prediction computation time',
                                        registry=self.registry)


class MetricsMiddleware:
    def __init__(self, app, metrics):
        self.app, self.metrics = app, metrics

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or scope.get('path') == '/metrics':
            return await self.app(scope, receive, send)
        start, status = perf_counter(), 500

        async def observe(message):
            nonlocal status
            if message['type'] == 'http.response.start':
                status = message['status']
            await send(message)

        try:
            await self.app(scope, receive, observe)
        finally:
            route = getattr(scope.get('route'), 'path', 'unmatched')
            method = scope.get('method', 'OTHER')
            if method not in {'GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS'}:
                method = 'OTHER'
            self.metrics.requests.labels(method, route, str(status)).inc()
            self.metrics.latency.labels(method, route).observe(perf_counter() - start)

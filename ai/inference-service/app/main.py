from contextlib import asynccontextmanager
import os
import secrets
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
import torch

from .runtime import Predictor
from .schemas import PredictRequest, Prediction
from .metrics import Metrics, MetricsMiddleware


def create_app(artifact_dir: Path | None = None):
    monitoring = os.environ.get('METRICS_ENABLED', 'false').lower() == 'true'
    password = os.environ.get('OLIVESMART_METRICS_PASSWORD', '')
    if monitoring and len(password) < 24:
        raise ValueError('Metrics collector secret must contain at least 24 characters')
    metrics = Metrics() if monitoring else None
    @asynccontextmanager
    async def lifespan(app):
        threads = int(os.environ.get('INFERENCE_THREADS', '2'))
        if not 1 <= threads <= 32:
            raise ValueError('INFERENCE_THREADS must be between 1 and 32')
        torch.set_num_threads(threads)
        directory = artifact_dir or Path(os.environ.get('MODEL_DIR',
            str(Path(__file__).resolve().parents[1] / 'artifacts')))
        app.state.predictor = Predictor(directory)
        yield
        del app.state.predictor

    app = FastAPI(title='OliveSmart NDVI inference', version='1.0.0', lifespan=lifespan,
                  description='Internal CPU service. Six completed months -> next-month NDVI. No agronomic diagnosis.')
    app.state.metrics = metrics
    if monitoring:
        app.add_middleware(MetricsMiddleware, metrics=metrics)
        basic = HTTPBasic(auto_error=False)

        @app.get('/metrics', include_in_schema=False)
        def prometheus(credentials: HTTPBasicCredentials | None = Depends(basic)):
            # Compare bytes so non-ASCII credentials are safely rejected too.
            username_ok = credentials is not None and secrets.compare_digest(credentials.username.encode(), b'prometheus')
            password_ok = credentials is not None and secrets.compare_digest(credentials.password.encode(), password.encode())
            if not (username_ok and password_ok):
                raise HTTPException(401, 'Collector authentication required', headers={'WWW-Authenticate': 'Basic'})
            return Response(generate_latest(metrics.registry), headers={'Content-Type': CONTENT_TYPE_LATEST})

    @app.get('/health')
    def health(request: Request):
        return {'status': 'ok', 'model_loaded': True,
                'model_version': request.app.state.predictor.manifest['model_version']}

    @app.get('/model-info')
    def model_info(request: Request):
        m = request.app.state.predictor.manifest
        return {k: m[k] for k in ['model_version', 'preprocessing_version', 'family',
                                 'features', 'window', 'horizon_months', 'source_run']}

    @app.post('/predict', response_model=Prediction)
    def predict(payload: PredictRequest, request: Request):
        if metrics is None:
            return request.app.state.predictor.predict(payload)
        with metrics.prediction_time.time():
            try:
                result = request.app.state.predictor.predict(payload)
            except Exception:
                metrics.predictions.labels('error').inc()
                raise
            metrics.predictions.labels('success').inc()
            return result

    @app.exception_handler(RuntimeError)
    async def inference_error(request: Request, exc: RuntimeError):
        return JSONResponse(status_code=503, content={'code': 'inference_unavailable',
                            'message': 'Prediction could not be computed; no fallback value was generated.'})

    return app


app = create_app()

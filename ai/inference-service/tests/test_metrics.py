import pytest
from fastapi.testclient import TestClient
from prometheus_client import generate_latest

from app.main import create_app

PASSWORD = 'test-only-collector-secret-827456'


def enabled(monkeypatch, artifacts):
    monkeypatch.setenv('METRICS_ENABLED', 'true')
    monkeypatch.setenv('OLIVESMART_METRICS_PASSWORD', PASSWORD)
    return create_app(artifacts)


def test_metrics_requires_own_credentials(monkeypatch, artifacts):
    with TestClient(enabled(monkeypatch, artifacts)) as client:
        assert client.get('/metrics').status_code == 401
        assert client.get('/metrics', auth=('prometheus', 'wrong')).status_code == 401
        assert client.get('/metrics', auth=('someone', PASSWORD)).status_code == 401
        response = client.get('/metrics', auth=('prometheus', PASSWORD))
        assert response.status_code == 200
        assert 'text/plain' in response.headers['content-type']
        assert 'python_info' in response.text
        assert PASSWORD not in response.text


def test_prediction_success_validation_and_errors_are_distinguished(monkeypatch, artifacts, payload):
    with TestClient(enabled(monkeypatch, artifacts)) as client:
        assert client.post('/predict', json=payload).status_code == 200
        assert client.post('/predict', json={}).status_code == 422

        def fail(_):
            raise RuntimeError('private details')

        client.app.state.predictor.predict = fail
        assert client.post('/predict', json=payload).status_code == 503
        text = client.get('/metrics', auth=('prometheus', PASSWORD)).text
        assert 'olivesmart_inference_total{result="success"} 1.0' in text
        assert 'olivesmart_inference_total{result="error"} 1.0' in text
        assert 'olivesmart_inference_duration_seconds_count 2.0' in text
        for status in (200, 422, 503):
            assert f'route="/predict",status="{status}"}} 1.0' in text
        assert 'private details' not in text
        assert payload['observations'][0]['month'] not in text


def test_unknown_urls_do_not_create_unbounded_labels(monkeypatch, artifacts):
    with TestClient(enabled(monkeypatch, artifacts)) as client:
        client.get('/parcels/private-id-123')
        client.get('/parcels/another-private-id')
        text = client.get('/metrics', auth=('prometheus', PASSWORD)).text
        assert 'route="unmatched",status="404"} 2.0' in text
        assert 'private-id' not in text
        assert 'route="/metrics"' not in text


def test_monitoring_disabled_by_default(monkeypatch, artifacts):
    monkeypatch.delenv('METRICS_ENABLED', raising=False)
    with TestClient(create_app(artifacts)) as client:
        assert client.get('/metrics').status_code == 404


def test_monitoring_fails_closed_without_secret(monkeypatch, artifacts):
    monkeypatch.setenv('METRICS_ENABLED', 'true')
    monkeypatch.delenv('OLIVESMART_METRICS_PASSWORD', raising=False)
    with pytest.raises(ValueError, match='collector secret'):
        create_app(artifacts)


def test_registries_are_isolated_between_app_instances(monkeypatch, artifacts):
    with TestClient(enabled(monkeypatch, artifacts)) as client:
        client.get('/health')
        assert 'olivesmart_http_requests_total{method="GET",route="/health",status="200"} 1.0' in generate_latest(client.app.state.metrics.registry).decode()
    with TestClient(enabled(monkeypatch, artifacts)) as client:
        assert 'route="/health"' not in generate_latest(client.app.state.metrics.registry).decode()

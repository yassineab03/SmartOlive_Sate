import copy
import json
import hashlib

from fastapi.testclient import TestClient
import numpy as np
import pytest

from app.main import create_app
from app.runtime import ArtifactError, Predictor
from app.schemas import PredictRequest


def test_health_info_prediction_and_year_boundary(artifacts, payload):
    with TestClient(create_app(artifacts)) as client:
        assert client.get('/health').json()['model_loaded']
        assert client.get('/model-info').json()['features'][0] == 'NDVI'
        r = client.post('/predict', json=payload)
        assert r.status_code == 200
        assert r.json()['target_month'] == '2024-01'
        assert r.json()['model_version'] == 'synthetic-test-only'
        assert np.isfinite(r.json()['predicted_ndvi'])
        assert client.post('/predict', json=payload).json() == r.json()
        assert client.get('/openapi.json').json()['paths']['/predict']['post']


@pytest.mark.parametrize('case', ['short', 'long', 'duplicate', 'reversed', 'gap', 'missing',
    'none', 'string', 'bool', 'ndvi_range', 'negative_red', 'rejected', 'accepted_string', 'extra', 'future'])
def test_invalid_input(artifacts, payload, case):
    if case == 'short': payload['observations'].pop()
    if case == 'long': payload['observations'].append(copy.deepcopy(payload['observations'][-1]))
    if case == 'duplicate': payload['observations'][1]['month'] = '2023-07'
    if case == 'reversed': payload['observations'].reverse()
    if case == 'gap': payload['observations'][1]['month'] = '2023-09'
    if case == 'missing': del payload['observations'][0]['ndvi']
    if case == 'none': payload['observations'][0]['savi'] = None
    if case == 'string': payload['observations'][0]['ndvi'] = '0.5'
    if case == 'bool': payload['observations'][0]['ndvi'] = True
    if case == 'ndvi_range': payload['observations'][0]['ndvi'] = 2
    if case == 'negative_red': payload['observations'][0]['red'] = -.1
    if case == 'rejected': payload['observations'][0]['accepted'] = False
    if case == 'accepted_string': payload['observations'][0]['accepted'] = 'true'
    if case == 'extra': payload['observations'][0]['month_sin'] = 0
    if case == 'future':
        for i, observation in enumerate(payload['observations']): observation['month'] = f'2099-{i+1:02d}'
    with TestClient(create_app(artifacts)) as client:
        assert client.post('/predict', json=payload).status_code == 422


@pytest.mark.parametrize('value', [float('nan'), float('inf'), -float('inf')])
def test_nonfinite_rejected(payload, value):
    payload['observations'][0]['nir'] = value
    with pytest.raises(ValueError): PredictRequest.model_validate(payload)


def test_missing_model_refuses_startup(tmp_path):
    with pytest.raises(ArtifactError):
        with TestClient(create_app(tmp_path)): pass


def test_tampered_weights_refuse_startup(artifacts):
    with (artifacts / 'weights.pt').open('ab') as stream: stream.write(b'tampered')
    with pytest.raises(ArtifactError, match='Integrity mismatch'):
        Predictor(artifacts)


def test_incompatible_feature_order_refuses_startup(artifacts):
    path = artifacts / 'manifest.json'
    m = json.loads(path.read_text()); m['features'].reverse(); path.write_text(json.dumps(m))
    with pytest.raises(ArtifactError): Predictor(artifacts)


def test_seasonal_features_are_computed_from_input_month(payload):
    features = Predictor.features(PredictRequest.model_validate(payload))
    np.testing.assert_allclose(features[0, 4:], [-.5, -np.sqrt(3)/2], atol=1e-7)
    np.testing.assert_allclose(features[-1, 4:], [0, 1], atol=1e-7)


def test_failing_inference_has_no_fallback(artifacts, payload):
    with TestClient(create_app(artifacts)) as client:
        def fail(_): raise RuntimeError('internal details')
        client.app.state.predictor.predict = fail
        response = client.post('/predict', json=payload)
        assert response.status_code == 503
        assert 'predicted_ndvi' not in response.json()
        assert 'internal details' not in response.text


@pytest.mark.parametrize('change', ['negative_scale', 'wrong_length', 'bad_state', 'wrong_window'])
def test_incompatible_package(artifacts, change):
    path = artifacts / 'manifest.json'
    manifest = json.loads(path.read_text())
    if change == 'wrong_window': manifest['window'] = 12
    if change in ('negative_scale', 'wrong_length'):
        normal = artifacts / 'normalization.json'
        data = json.loads(normal.read_text())
        data['feature_scale'] = [-1] * 6 if change == 'negative_scale' else [1] * 5
        normal.write_text(json.dumps(data))
        manifest['files_sha256']['normalization.json'] = hashlib.sha256(normal.read_bytes()).hexdigest()
    if change == 'bad_state':
        import torch
        torch.save({}, artifacts / 'weights.pt')
        manifest['files_sha256']['weights.pt'] = hashlib.sha256((artifacts / 'weights.pt').read_bytes()).hexdigest()
    path.write_text(json.dumps(manifest))
    with pytest.raises(ArtifactError): Predictor(artifacts)


def test_current_month_refused(payload):
    from datetime import datetime, timezone
    end = datetime.now(timezone.utc)
    index = end.year * 12 + end.month - 1
    for i, observation in enumerate(payload['observations']):
        year, month = divmod(index - 5 + i, 12)
        observation['month'] = f'{year:04d}-{month+1:02d}'
    with pytest.raises(ValueError, match='completed'):
        PredictRequest.model_validate(payload)

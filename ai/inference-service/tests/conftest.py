"""Synthetic artifacts exercise API behavior, not scientific model performance."""
from pathlib import Path
import hashlib
import json
import sys

import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.model import ForecastGRU
from app.runtime import FEATURES


@pytest.fixture
def artifacts(tmp_path):
    torch.manual_seed(0)
    torch.save(ForecastGRU(4).state_dict(), tmp_path / 'weights.pt')
    normalization = dict(feature_mean=[0]*6, feature_scale=[1]*6,
                         target_mean=[0], target_scale=[1])
    (tmp_path / 'normalization.json').write_text(json.dumps(normalization))
    manifest = dict(schema_version=1, model_version='synthetic-test-only',
        preprocessing_version='synthetic', source_run='synthetic', family='GRU', hidden=4,
        features=FEATURES, window=6, horizon_months=1, outputs=1,
        seasonal_formula='sin(2*pi*month/12),cos(2*pi*month/12)',
        files_sha256={name: hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
                      for name in ['weights.pt', 'normalization.json']})
    (tmp_path / 'manifest.json').write_text(json.dumps(manifest))
    return tmp_path


@pytest.fixture
def payload():
    return dict(observations=[dict(month=f'2023-{month:02d}', ndvi=.55, savi=.4,
                                  red=.12, nir=.35, accepted=True) for month in range(7, 13)])

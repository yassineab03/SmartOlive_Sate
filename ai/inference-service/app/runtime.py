import hashlib
import json
from pathlib import Path

import numpy as np
import torch

from .model import ForecastGRU
from .schemas import PredictRequest, next_month

FEATURES = ['NDVI', 'savi', 'red', 'nir', 'month_sin', 'month_cos']
WARNINGS = [
    'One-step NDVI forecast; not a water-stress or disease diagnosis.',
    'Retrospective research evaluation; prospective agronomic reliability is not established.',
    'No calibrated confidence interval. Output is not clipped to [-1, 1].',
]


class ArtifactError(RuntimeError):
    pass


class Predictor:
    def __init__(self, directory: Path):
        try:
            self.manifest = json.loads((directory / 'manifest.json').read_text(encoding='utf-8'))
            m = self.manifest
            if (m['schema_version'] != 1 or m['family'] != 'GRU' or m['features'] != FEATURES
                    or m['window'] != 6 or m['horizon_months'] != 1 or m['outputs'] != 1
                    or m['seasonal_formula'] != 'sin(2*pi*month/12),cos(2*pi*month/12)'
                    or not isinstance(m['hidden'], int) or not 1 <= m['hidden'] <= 256
                    or not m['model_version'] or not m['preprocessing_version']):
                raise ValueError('Incompatible model contract')
            if set(m['files_sha256']) != {'weights.pt', 'normalization.json'}:
                raise ValueError('Unexpected artifact files')
            for name, expected in m['files_sha256'].items():
                with (directory / name).open('rb') as stream:
                    actual = hashlib.file_digest(stream, 'sha256').hexdigest()
                if actual != expected:
                    raise ValueError(f'Integrity mismatch: {name}')
            n = json.loads((directory / 'normalization.json').read_text(encoding='utf-8'))
            self.mean = np.asarray(n['feature_mean'], dtype=np.float64)
            self.scale = np.asarray(n['feature_scale'], dtype=np.float64)
            self.target_mean = np.asarray(n['target_mean'], dtype=np.float64)
            self.target_scale = np.asarray(n['target_scale'], dtype=np.float64)
            if (self.mean.shape != (6,) or self.scale.shape != (6,)
                    or self.target_mean.shape != (1,) or self.target_scale.shape != (1,)
                    or not all(np.isfinite(a).all() for a in
                               (self.mean, self.scale, self.target_mean, self.target_scale))
                    or (self.scale <= 0).any() or (self.target_scale <= 0).any()):
                raise ValueError('Invalid normalization parameters')
            self.model = ForecastGRU(m['hidden'])
            state = torch.load(directory / 'weights.pt', map_location='cpu', weights_only=True)
            self.model.load_state_dict(state, strict=True)
            if not all(torch.isfinite(t).all() for t in self.model.state_dict().values()):
                raise ValueError('Nonfinite model weights')
            self.model.eval()
            with torch.inference_mode():
                probe = self.model(torch.zeros((1, 6, 6)))
            if probe.shape != (1, 1) or not torch.isfinite(probe).all():
                raise ValueError('Invalid model output')
        except Exception as exc:
            raise ArtifactError(f'Cannot load compatible inference artifacts from {directory}: {exc}') from exc

    @staticmethod
    def features(request: PredictRequest):
        rows = []
        for o in request.observations:
            phase = 2 * np.pi * int(o.month[5:]) / 12
            rows.append([o.ndvi, o.savi, o.red, o.nir, np.sin(phase), np.cos(phase)])
        # Research samples are cast to float32 BEFORE StandardScaler.transform.
        return np.asarray(rows, dtype=np.float32)

    def scale_features(self, raw):
        # Preserve sklearn StandardScaler's in-place float32 rounding order.
        scaled = raw.copy()
        scaled -= self.mean
        scaled /= self.scale
        return scaled

    def predict(self, request: PredictRequest):
        x = self.scale_features(self.features(request))
        with torch.inference_mode():
            output = self.model(torch.from_numpy(x[None])).numpy().copy()
        # The research target scaler inverse_transform also operates in place.
        output *= self.target_scale
        output += self.target_mean
        prediction = float(output[0, 0])
        if not np.isfinite(prediction):
            raise RuntimeError('Nonfinite prediction')
        warnings = list(WARNINGS)
        if abs(prediction) > 1:
            warnings.append('Predicted NDVI outside physical [-1, 1]; inspect before use.')
        return dict(target_month=next_month(request.observations[-1].month),
                    predicted_ndvi=prediction, model_version=self.manifest['model_version'],
                    preprocessing_version=self.manifest['preprocessing_version'],
                    horizon_months=1, warnings=warnings)

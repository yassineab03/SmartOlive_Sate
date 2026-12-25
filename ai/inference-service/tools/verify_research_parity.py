"""Real-data scientific concordance, separate from synthetic unit tests."""
from pathlib import Path
import argparse
import ast
import hashlib
import json
import sys

import joblib
import numpy as np
import pandas as pd
import torch
from torch import nn
from fastapi.testclient import TestClient

SERVICE = Path(__file__).resolve().parents[1]
ROOT = SERVICE.parents[1]
sys.path.insert(0, str(SERVICE))
from app.main import create_app
from app.runtime import Predictor
from app.schemas import PredictRequest


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', help='Also compare a running HTTP service (e.g. Docker)')
    args = parser.parse_args()
    research = ROOT / 'ai/research'
    package = SERVICE / 'artifacts'
    manifest = json.loads((package / 'manifest.json').read_text())
    run = research / manifest['source_run'] / 'sentinel_ndvi'
    for name, expected in manifest['source_files_sha256'].items():
        assert hashlib.sha256((run / name).read_bytes()).hexdigest() == expected
    # Use the actual research class definition without importing training or ML libraries.
    source = research / 'tools/run_multidataset_benchmark.py'
    tree = ast.parse(source.read_text(encoding='utf-8'))
    node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == 'SequenceNet')
    scope = {'nn': nn, 'torch': torch}
    exec(compile(ast.Module(body=[node], type_ignores=[]), str(source), 'exec'), scope)
    checkpoint = torch.load(run / 'GRU_50.pt', weights_only=True, map_location='cpu')
    model = scope['SequenceNet']('GRU', 6, checkpoint['params']['hidden'], 1)
    model.load_state_dict(checkpoint['state_dict']); model.eval()
    scalers = joblib.load(run / 'transformations.joblib')
    data_dir = research / 'data/processed/multidataset/sentinel_ndvi'
    input_manifest = json.loads((run / 'input_manifest.json').read_text())
    for name, expected in input_manifest['files_sha256'].items():
        assert hashlib.sha256((data_dir / name).read_bytes()).hexdigest() == expected
    arrays = np.load(data_dir / 'samples.npz')
    metadata = pd.read_csv(data_dir / 'samples.csv')
    monthly = pd.read_csv(research / 'data/processed/sentinel_enriched_2020_2025/monthly_history.csv')
    monthly = monthly.set_index(['parcel_id', 'month'])
    engine = Predictor(package)
    checks, api_errors, saved_errors, preprocess_errors, remote_errors = [], [], [], [], []
    from urllib.request import Request, urlopen
    with TestClient(create_app(package)) as client:
        for split in ['test', 'independent']:
            meta = metadata[metadata.split.eq(split)].reset_index(drop=True)
            saved = pd.read_csv(run / f'GRU_50_{split}_predictions.csv')
            indices = np.unique(np.linspace(0, len(meta)-1, 12).astype(int))
            # Explicitly exercise a December -> January forecast where present.
            january = np.flatnonzero(pd.to_datetime(meta.target_time).dt.month.eq(1))
            indices = np.unique(np.r_[indices, january[:1]])
            raw = arrays['X_' + split][indices]
            scaled = scalers['features'].transform(raw.reshape(-1, 6)).reshape(raw.shape).astype(np.float32)
            with torch.inference_mode():
                expected = scalers['target'].inverse_transform(model(torch.tensor(scaled)).numpy())[:, 0]
            for j, idx in enumerate(indices):
                row = meta.iloc[idx]
                months = pd.period_range(row.input_start, row.input_end, freq='M').astype(str)
                observations = []
                for month in months:
                    obs = monthly.loc[(row.unit, month)]
                    observations.append(dict(month=month, ndvi=float(obs.ndvi), savi=float(obs.savi),
                                             red=float(obs.red), nir=float(obs.nir), accepted=bool(obs.accepted)))
                body = dict(observations=observations)
                request = PredictRequest.model_validate(body)
                reconstructed = engine.features(request)
                np.testing.assert_allclose(reconstructed, raw[j], rtol=0, atol=1e-7)
                actual_scaled = engine.scale_features(reconstructed)
                np.testing.assert_allclose(actual_scaled, scaled[j], rtol=0, atol=1e-6)
                preprocess_errors.append(float(np.max(np.abs(actual_scaled-scaled[j]))))
                response = client.post('/predict', json=body)
                assert response.status_code == 200, response.text
                result = response.json()
                assert result['target_month'] == str(row.target_time)[:7]
                assert result['model_version'] == manifest['model_version']
                error = abs(result['predicted_ndvi'] - float(expected[j]))
                api_errors.append(error)
                saved_error = abs(result['predicted_ndvi']-float(saved.iloc[idx].predicted))
                saved_errors.append(saved_error)
                assert error < 1e-6 and saved_error < 1e-6
                if args.url:
                    with urlopen(Request(args.url.rstrip('/')+'/predict', data=json.dumps(body).encode(),
                                         headers={'Content-Type':'application/json'}),timeout=30) as r:
                        remote = json.load(r)
                    assert remote['model_version'] == manifest['model_version']
                    remote_error = abs(remote['predicted_ndvi']-float(expected[j]))
                    remote_errors.append(remote_error)
                    assert remote_error < 1e-6
                checks.append(dict(split=split,unit=row.unit,target_month=result['target_month'],error=error))
                if len(checks) == 1:
                    (SERVICE / 'examples').mkdir(exist_ok=True)
                    (SERVICE / 'examples/request.json').write_text(json.dumps(body,indent=2),encoding='utf-8')
                    (SERVICE / 'examples/response.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    report = dict(model_version=manifest['model_version'], samples_checked=len(checks),
                  max_api_vs_research_abs_error=max(api_errors),max_api_vs_saved_prediction_abs_error=max(saved_errors),
                  max_standardization_abs_error=max(preprocess_errors),tolerance=1e-6,
                  max_remote_http_vs_research_abs_error=max(remote_errors) if remote_errors else None,
                  remote_http_verified=bool(args.url),checks=checks)
    (package / 'parity_report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='checks'},indent=2))


if __name__ == '__main__': main()

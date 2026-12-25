"""Export the validation-selected active GRU; run with the trusted research venv."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil
import sys

import joblib
import numpy as np
import pandas as pd
import torch

SERVICE = Path(__file__).resolve().parents[1]
ROOT = SERVICE.parents[1]
sys.path.insert(0, str(SERVICE))
from app.runtime import FEATURES, Predictor


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=SERVICE / 'artifacts')
    args = parser.parse_args()
    research = ROOT / 'ai/research'
    active = json.loads((ROOT / 'docs/RECHERCHE_ACTIVE.json').read_text(encoding='utf-8'))
    run = (research / active['active_run']).resolve()
    if not run.is_relative_to(research.resolve()):
        raise ValueError('Active run must remain in research')
    scores = pd.read_csv(run / 'comparison.csv')
    validation = scores[(scores.dataset == 'sentinel_ndvi') & (scores.split == 'validation')]
    learned = validation[validation.model != 'Baseline']
    # The three GRU budgets converge to the same checkpoint. Break validation
    # ties by the documented smaller 50-epoch budget, never by test performance.
    candidates = learned[np.isclose(learned.rmse, learned.rmse.min(), rtol=0, atol=1e-10)]
    selected = candidates[candidates.model == 'GRU_50']
    if len(selected) != 1:
        raise ValueError('GRU_50 is no longer a validation winner; review the active model contract')
    winner = selected.iloc[0]
    folder = run / 'sentinel_ndvi'
    checkpoint = torch.load(folder / 'GRU_50.pt', weights_only=True, map_location='cpu')
    manifest = json.loads((folder / 'input_manifest.json').read_text(encoding='utf-8'))
    if checkpoint['features'] != FEATURES or manifest['features'] != FEATURES or checkpoint['outputs'] != 1:
        raise ValueError('Incompatible feature/target contract')
    # This pickle is our own local research artifact, never an uploaded user file.
    transforms = joblib.load(folder / 'transformations.joblib')
    feature, target = transforms['features'], transforms['target']
    normalization = dict(feature_mean=feature.mean_.tolist(), feature_scale=feature.scale_.tolist(),
                         target_mean=target.mean_.tolist(), target_scale=target.scale_.tolist())
    out = args.output.resolve()
    if out.exists() and any(out.iterdir()):
        raise FileExistsError('Choose an empty artifact output directory; existing versions are not overwritten')
    out.mkdir(parents=True, exist_ok=True)
    torch.save(checkpoint['state_dict'], out / 'weights.pt')
    (out / 'normalization.json').write_text(json.dumps(normalization, indent=2), encoding='utf-8')
    version = f"{run.name}-GRU_50-{digest(folder / 'GRU_50.pt')[:12]}"
    bundle = dict(schema_version=1, model_version=version, preprocessing_version=manifest['preparation_version'],
                  source_run=active['active_run'], family='GRU', hidden=checkpoint['params']['hidden'],
                  outputs=1, window=6, horizon_months=1, features=FEATURES,
                  seasonal_formula='sin(2*pi*month/12),cos(2*pi*month/12)',
                  validation_selection=dict(metric='rmse', value=float(winner.rmse), split='validation',
                      tie_break='documented smallest epoch budget among tied GRU winners', tolerance=1e-10),
                  source_files_sha256={name: digest(folder / name) for name in
                      ['GRU_50.pt', 'transformations.joblib', 'input_manifest.json']},
                  files_sha256={name: digest(out / name) for name in ['weights.pt', 'normalization.json']})
    (out / 'manifest.json').write_text(json.dumps(bundle, indent=2), encoding='utf-8')
    Predictor(out)  # integrity, shapes, parameters and model startup validation
    print(json.dumps({'model_version': version, 'output': str(out), 'validation_rmse': float(winner.rmse)}, indent=2))


if __name__ == '__main__':
    main()

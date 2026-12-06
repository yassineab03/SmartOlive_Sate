"""Check real-source hashes, temporal/holdout isolation and classification targets."""
from pathlib import Path
import json,hashlib
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
PREP=ROOT/'data/processed/multidataset'
suite=json.loads((PREP/'suite_manifest.json').read_text(encoding='utf-8'))
assert {m['name'] for m in suite}=={'sentinel_ndvi','drought_spad','drought_irrigation','olea_yield'}
for record in json.loads((ROOT/'data/raw/benchmark/download_audit.json').read_text(encoding='utf-8')):
    algo,expected=record['checksum'].split(':')
    assert hashlib.new(algo,(ROOT/record['file']).read_bytes()).hexdigest()==expected
for m in suite:
    path=PREP/m['name']
    for f,h in m['files_sha256'].items():assert hashlib.sha256((path/f).read_bytes()).hexdigest()==h
    d=pd.read_csv(path/'samples.csv');arrays=np.load(path/'samples.npz')
    for split in ['train','validation','test','independent']:
        assert len(arrays['X_'+split])==len(arrays['y_'+split])==int(d.split.eq(split).sum())==m['counts'][split]
        assert np.isfinite(arrays['X_'+split]).all() and np.isfinite(arrays['y_'+split]).all()
        if m['kind']=='classification':assert set(arrays['y_'+split])=={0,1,2,3}
    assert set(d.loc[d.split.eq('independent'),'unit']).isdisjoint(d.loc[~d.split.eq('independent'),'unit'])
    if m['kind']=='cross_sectional_regression':
        assert d.loc[d.split.eq('independent'),'unit'].str.startswith('FBS_').all()
        assert d.loc[~d.split.eq('independent'),'unit'].str.startswith('Settat_').all()
    else:
        for left,right in [('train','validation'),('validation','test')]:
            right_column='target_time' if m.get('preparation_version')=='causal_spatial100m_v2' else 'input_start'
            assert d.loc[d.split.eq(left),'target_time'].max()<d.loc[d.split.eq(right),right_column].min()
        if m['name'].startswith('drought'):
            assert pd.to_datetime(d.last_input_measurement).lt(pd.to_datetime(d.target_measurement)).all()
            assert arrays['X_train'].shape[1:]==(2,6)
            assert not any(s in m['features'] for s in ['Group','Olive_ID','Irrigation Regime','class'])
    print(m['name'],m['counts'])
satellite=json.loads((ROOT/'data/processed/model_inputs_sentinel/sentinel_ndvi/manifest.json').read_text(encoding='utf-8'))
if suite[0].get('preparation_version')=='causal_spatial100m_v2':
    active=json.loads((ROOT/'data/processed/satellite_reliability_v2/enriched/final_70_15_15/sentinel_ndvi/manifest.json').read_text(encoding='utf-8'))
    assert suite[0]['files_sha256']==active['files_sha256']
else:
    assert suite[0]['files_sha256']==satellite['files_sha256']
print('OK: all sources verified; satellite baseline preserved and active version consistent; causal chronology and unit isolation checked.')

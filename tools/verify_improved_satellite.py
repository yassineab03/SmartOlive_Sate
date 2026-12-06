"""Validate versioned enrichment and causal forecasting with independent checks."""
from pathlib import Path
import hashlib,json
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/processed/sentinel_enriched_2020_2025'
OUT=ROOT/'outputs/dataset_improvement'
def main():
    status=json.loads((DATA/'status.json').read_text(encoding='utf-8'))
    assert status['complete'] and not status['errors']
    d=pd.read_csv(DATA/'monthly_history.csv')
    oldpath=ROOT/'data/processed/sentinel_history_2021_2025/monthly_history.csv'
    assert hashlib.sha256(oldpath.read_bytes()).hexdigest()==status['source_sha256']
    assert hashlib.sha256((DATA/'monthly_history.csv').read_bytes()).hexdigest()==status['dataset_sha256']
    old=pd.read_csv(oldpath);old=old[old.accepted]
    paired=old.merge(d,on=['parcel_id','month'],suffixes=('_old','_new'),validate='one_to_one')
    assert len(paired)==len(old)
    for c in ['ndvi','savi','red','nir']:assert np.allclose(paired[c+'_old'],paired[c+'_new'],rtol=0,atol=1e-12)
    assert not d.duplicated(['parcel_id','month']).any()
    assert len(d)==563*72
    good=d[d.accepted]
    assert len(good)==status['accepted']
    assert good.ndvi.between(-1,1).all() and good.valid_fraction.ge(.6).all()
    assert good.n_pixels.ge(9).all() and d.stress_label.isna().all()
    assert d.loc[~d.accepted,['ndvi','savi','red','nir']].isna().all().all()
    checked=set()
    for row in good[good.provider.ne('earthsearch_c1_baseline')].itertuples():
        patch=ROOT/row.patch_file
        if patch not in checked:
            info=json.loads(patch.with_suffix('.json').read_text(encoding='utf-8'))
            assert hashlib.sha256(patch.read_bytes()).hexdigest()==info['sha256']
            assert all('?' not in v['href'] for v in info['assets'].values())
            checked.add(patch)
        if row.provider=='planetary_computer':
            assert hashlib.sha256((ROOT/row.calibration_xml).read_bytes()).hexdigest()==row.calibration_sha256
    calibration=json.loads((OUT/'calibration_overlap.json').read_text(encoding='utf-8'))
    assert calibration['passed']
    suites=[]
    for path in (ROOT/'data/processed/satellite_reliability_v2').glob('*/*/suite_manifest.json'):
        m=json.loads(path.read_text(encoding='utf-8'))[0];p=path.parent/'sentinel_ndvi'
        for f,h in m['files_sha256'].items():assert hashlib.sha256((p/f).read_bytes()).hexdigest()==h
        meta=pd.read_csv(p/'samples.csv');a=np.load(p/'samples.npz')
        assert pd.to_datetime(meta.last_input_acquisition,utc=True,format='ISO8601').lt(pd.to_datetime(meta.target_acquisition,utc=True,format='ISO8601')).all()
        assert set(meta.loc[meta.split.eq('independent'),'spatial_group']).isdisjoint(meta.loc[~meta.split.eq('independent'),'spatial_group'])
        for s,n in m['counts'].items():
            assert len(a['X_'+s])==len(a['y_'+s])==n
            assert a['X_'+s].shape[1:]==(6,6) and np.isfinite(a['X_'+s]).all()
        suites.append(dict(source=path.parent.parent.name,fold=path.parent.name,counts=m['counts'],target_months=m['target_months']))
    assert len(suites)==7
    report=dict(status='verified',old_observations_preserved=len(old),valid=len(good),added=status['added_valid'],
        patch_files_checked=len(checked),source_calibration=calibration,suites=suites,
        dataset_sha256=status['dataset_sha256'],
        geometry_sha256=hashlib.sha256((ROOT/'data/processed/sentinel_history_2021_2025/parcels.geojson').read_bytes()).hexdigest(),
        preparation_source_sha256=hashlib.sha256((ROOT/'tools/prepare_improved_satellite.py').read_bytes()).hexdigest())
    (OUT/'verification_v2.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k!='suites'},indent=2))

if __name__=='__main__':main()

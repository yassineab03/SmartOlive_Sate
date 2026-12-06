"""Causal forecasting datasets with buffered spatial holdout and rolling folds.

Target time, not input-window membership, determines split. Past validation/test
observations may supply context only when already observed at forecast time.
No future labels, no interpolation, and no fitted preprocessing here.
"""
from pathlib import Path
import argparse,hashlib,json
import numpy as np
import pandas as pd
import geopandas as gpd

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/processed/sentinel_enriched_2020_2025'
OUT=ROOT/'data/processed/satellite_reliability_v2'
FEATURES=['NDVI','savi','red','nir','month_sin','month_cos']

def spatial_partition():
    parcels=gpd.read_file(ROOT/'data/processed/sentinel_history_2021_2025/parcels.geojson').reset_index(drop=True)
    metric=parcels.to_crs(32629)
    pairs=metric.sindex.query(metric.geometry,predicate='dwithin',distance=100)
    parent=list(range(len(parcels)))
    def find(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    for i,j in zip(*pairs):
        if i<j:parent[find(i)]=find(j)
    components={}
    for i in range(len(parcels)):components.setdefault(find(i),[]).append(parcels.parcel_id.iloc[i])
    groups={pid:min(ids) for ids in components.values() for pid in ids}
    parcels['spatial_group']=parcels.parcel_id.map(groups)
    held=set()
    for _,g in parcels.groupby('zone'):
        ids=sorted(g.spatial_group.unique(),key=lambda s:hashlib.sha256(s.encode()).hexdigest())
        if len(ids)<2:continue
        held.update(ids[:max(1,round(.2*len(ids)))])
    parcels['reserved']=parcels.spatial_group.isin(held)
    # A 100m connectivity graph guarantees no edge crosses the holdout boundary.
    assert all(parcels.reserved.iloc[i]==parcels.reserved.iloc[j] for i,j in zip(*pairs))
    return parcels[['parcel_id','zone','spatial_group','reserved']]

def build(frame,partition,folder,train_end,val_end,test_end,source_name):
    folder.mkdir(parents=True,exist_ok=True)
    d=frame.merge(partition,on='parcel_id',validate='many_to_one').copy()
    d['time']=pd.to_datetime(d.month)
    d['NDVI']=d.ndvi
    d['month_sin']=np.sin(2*np.pi*d.time.dt.month/12)
    d['month_cos']=np.cos(2*np.pi*d.time.dt.month/12)
    d['acq']=pd.to_datetime(d.acquisition_date,utc=True,format='ISO8601')
    records=[];values={s:[] for s in ['train','validation','test','independent']};targets={s:[] for s in values}
    for pid,g in d.groupby('parcel_id'):
        g=g.sort_values('time').reset_index(drop=True)
        for i in range(6,len(g)):
            window=g.iloc[i-6:i];y=g.iloc[i]
            if y.time>pd.Timestamp(test_end):continue
            if not g.iloc[i-6:i+1].accepted.all():continue
            # Require consecutive calendar months, not simply adjacent records.
            periods=g.iloc[i-6:i+1].time.dt.to_period('M').astype('int64').to_numpy()
            if not (np.diff(periods)==1).all():continue
            if not (window.acq<y.acq).all():raise ValueError('Input observation at/after target')
            split='train' if y.time<=pd.Timestamp(train_end) else 'validation' if y.time<=pd.Timestamp(val_end) else 'test'
            if y.reserved:
                if split!='test':continue
                split='independent'
            x=window[FEATURES].to_numpy(dtype=np.float32)
            if not np.isfinite(x).all() or not np.isfinite(y.ndvi):continue
            values[split].append(x);targets[split].append(y.ndvi)
            records.append(dict(unit=pid,region=y.region,spatial_group=y.spatial_group,split=split,
                input_start=str(window.time.iloc[0]),input_end=str(window.time.iloc[-1]),target_time=str(y.time),
                last_input_acquisition=str(window.acq.iloc[-1]),target_acquisition=str(y.acq),
                origin_time=str(y.time),source=source_name))
    meta=pd.DataFrame(records)
    assert set(meta.loc[meta.split.eq('independent'),'spatial_group']).isdisjoint(meta.loc[~meta.split.eq('independent'),'spatial_group'])
    # Chronology applies to targets; past causal context is intentionally shared.
    for left,right in [('train','validation'),('validation','test')]:
        assert meta.loc[meta.split.eq(left),'target_time'].max()<meta.loc[meta.split.eq(right),'target_time'].min()
    arrays={}
    for s in values:
        if not values[s]:raise ValueError(f'Empty {source_name}/{folder.name}/{s}')
        arrays['X_'+s]=np.asarray(values[s],dtype=np.float32);arrays['y_'+s]=np.asarray(targets[s],dtype=np.float32)
    np.savez_compressed(folder/'samples.npz',**arrays)
    meta.to_csv(folder/'samples.csv',index=False)
    m=dict(name='sentinel_ndvi',kind='regression',features=FEATURES,preparation_version='causal_spatial100m_v2',
        description='Next-month NDVI from six real completed months; causal past context across split boundaries.',
        counts=meta.groupby('split').size().to_dict(),units=meta.groupby('split').unit.nunique().to_dict(),
        target_months={s:sorted(meta.loc[meta.split.eq(s),'target_time'].str[:7].unique()) for s in values},
        provenance=['https://doi.org/10.6084/m9.figshare.28486022.v2'],
        boundaries=dict(train_end=train_end,validation_end=val_end,test_end=test_end),
        limitations=['Retrospective benchmark: 2025 previously consulted, not a new untouched final test.',
            '100m-connected spatial groups are not verified independent farms.',
            'Crop continuity on added historical years unverified; do not equate more rows with effective independent samples.',
            'Causal rolling one-step forecasts use already observed previous months, not a multi-month open-loop forecast.',
            'No stress ground truth. No interpolation or synthetic augmentation.'],
        files_sha256={f:hashlib.sha256((folder/f).read_bytes()).hexdigest() for f in ['samples.npz','samples.csv']})
    (folder/'manifest.json').write_text(json.dumps(m,indent=2,ensure_ascii=False),encoding='utf-8')
    print(source_name,folder.parent.name,m['counts'],flush=True)
    return m

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--allow-partial',action='store_true');args=ap.parse_args()
    status=json.loads((DATA/'status.json').read_text(encoding='utf-8'))
    if not status['complete'] and not args.allow_partial:raise ValueError('Finish and verify enrichment first')
    # Notebook re-execution may safely reuse a fully verified immutable preparation.
    # This avoids rewriting files while a separate audit loads the same snapshots.
    report_path=ROOT/'outputs/dataset_improvement/verification_v2.json'
    if not args.allow_partial and report_path.exists():
        report=json.loads(report_path.read_text(encoding='utf-8'))
        geometry=ROOT/'data/processed/sentinel_history_2021_2025/parcels.geojson'
        expected=dict(dataset_sha256=hashlib.sha256((DATA/'monthly_history.csv').read_bytes()).hexdigest(),
            geometry_sha256=hashlib.sha256(geometry.read_bytes()).hexdigest(),
            preparation_source_sha256=hashlib.sha256((ROOT/'tools/prepare_improved_satellite.py').read_bytes()).hexdigest())
        valid=all(report.get(k)==v for k,v in expected.items())
        paths=list(OUT.glob('*/*/suite_manifest.json'))
        if valid and len(paths)==7:
            for path in paths:
                m=json.loads(path.read_text(encoding='utf-8'))[0]
                valid &= all(hashlib.sha256((path.parent/'sentinel_ndvi'/f).read_bytes()).hexdigest()==h for f,h in m['files_sha256'].items())
            if valid:
                print('Reusing seven hash-verified prepared datasets; source and geometry unchanged.')
                return
    OUT.mkdir(parents=True,exist_ok=True)
    partition=spatial_partition();partition.to_csv(OUT/'spatial_groups_100m.csv',index=False)
    enhanced=pd.read_csv(DATA/'monthly_history.csv')
    original=pd.read_csv(ROOT/'data/processed/sentinel_history_2021_2025/monthly_history.csv')
    # Keep fixed dates and identical holdout groups for an honest enrichment ablation.
    protocols=[('final','2024-06-01','2025-03-01','2025-12-01'),
        ('rolling_2023','2022-12-01','2023-06-01','2023-12-01'),
        ('rolling_2024','2023-12-01','2024-06-01','2024-12-01')]
    for source,frame in [('original',original),('enriched',enhanced)]:
        for fold,t,v,e in protocols:
            folder=OUT/source/fold
            m=build(frame,partition,folder/'sentinel_ndvi',t,v,e,source)
            (folder/'suite_manifest.json').write_text(json.dumps([m],indent=2,ensure_ascii=False),encoding='utf-8')
    prepare_active_profile()
    (OUT/'active_suite.json').write_text(json.dumps(dict(data_dir=str((OUT/'enriched/final_70_15_15').relative_to(ROOT)),
        original_sha256=status['source_sha256'],enriched_sha256=status['dataset_sha256'],
        scientific_status='Dataset enrichment and retrospective validation; reliability gain must be measured.'),indent=2),encoding='utf-8')

def prepare_active_profile():
    """Keep requested 70/15/15 on the new 72-month grid (50/11/11 after rounding)."""
    status=json.loads((DATA/'status.json').read_text(encoding='utf-8'))
    assert status['complete'] and not status['errors']
    partition=spatial_partition()
    frame=pd.read_csv(DATA/'monthly_history.csv')
    folder=OUT/'enriched/final_70_15_15'
    m=build(frame,partition,folder/'sentinel_ndvi','2024-02-01','2025-01-01','2025-12-01','enriched')
    m['calendar_split']=dict(train_months=50,validation_months=11,test_months=11,ratios='70/15/15 rounded to calendar months')
    (folder/'sentinel_ndvi/manifest.json').write_text(json.dumps(m,indent=2,ensure_ascii=False),encoding='utf-8')
    (folder/'suite_manifest.json').write_text(json.dumps([m],indent=2,ensure_ascii=False),encoding='utf-8')

if __name__=='__main__':main()

"""Supplement the frozen enriched benchmark; never overwrite primary results."""
from pathlib import Path
import subprocess, sys, json, hashlib, time
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs/article_revision_20261205'
OUT.mkdir(parents=True,exist_ok=True)
PRIMARY=ROOT/'outputs/benchmarks/sentinel_enriched_active_20261205'
INPUT=ROOT/'data/processed/multidataset/sentinel_ndvi'

def score(y,p):
    return dict(n=len(y),mae=float(np.mean(np.abs(y-p))),rmse=float(np.sqrt(np.mean((y-p)**2))),
                r2=float(1-np.sum((y-p)**2)/np.sum((y-y.mean())**2)),bias=float(np.mean(p-y)))

def supplements():
    m=json.loads((INPUT/'manifest.json').read_text())
    for f,h in m['files_sha256'].items():assert hashlib.sha256((INPUT/f).read_bytes()).hexdigest()==h
    z=np.load(INPUT/'samples.npz');meta=pd.read_csv(INPUT/'samples.csv')
    history=pd.read_csv(ROOT/'data/processed/sentinel_enriched_2020_2025/monthly_history.csv')
    history=history[history.accepted.eq(True)].copy()
    history['time']=pd.to_datetime(history.month)
    history['acq']=pd.to_datetime(history.acquisition_date,utc=True,format='ISO8601')
    held=set(meta.loc[meta.split.eq('independent'),'unit'])
    assert held.isdisjoint(set(meta.loc[~meta.split.eq('independent'),'unit']))
    fit=history[(~history.parcel_id.isin(held)) & (history.time<=pd.Timestamp(m['boundaries']['train_end']))]
    climate=fit.groupby(fit.time.dt.month).ndvi.mean().to_dict()
    lookup={(r.parcel_id,r.month): (r.ndvi,r.acq) for r in history.itertuples()}
    rows=[]
    for split in ['validation','test','independent']:
        frame=meta[meta.split.eq(split)].copy().reset_index(drop=True)
        y=z['y_'+split].astype(float)
        cp=np.array([climate[pd.Timestamp(t).month] for t in frame.target_time])
        annual=cp.copy();available=np.zeros(len(frame),dtype=bool)
        for i,r in enumerate(frame.itertuples()):
            target=pd.Timestamp(r.target_time)
            old=lookup.get((r.unit,(target-pd.DateOffset(years=1)).strftime('%Y-%m')))
            if old is not None and old[1]<target.tz_localize('UTC'):
                annual[i]=old[0];available[i]=True
        for name,p in [('MonthlyClimatology',cp),('SeasonalPersistence',annual)]:
            rows.append(dict(model=name,split=split,**score(y,p),annual_available=int(available.sum()),
                             fallback_count=int((~available).sum()) if name=='SeasonalPersistence' else 0))
            export=frame.assign(observed=y,predicted=p)
            export.to_csv(OUT/f'{name}_{split}_predictions.csv',index=False)
    pd.DataFrame(rows).to_csv(OUT/'seasonal_baselines.csv',index=False)
    print('SEASONAL BASELINES',rows,flush=True)
    # Fixed primary RF configuration: same six-month cohort and no test tuning.
    rows=[]
    scaler=joblib.load(PRIMARY/'sentinel_ndvi/transformations.joblib')['features']
    scaled={s:scaler.transform(z['X_'+s].reshape(-1,6)).reshape(z['X_'+s].shape).astype(np.float32)
            for s in ['train','validation','test','independent']}
    for variant,idx in [('without_SAVI',[0,2,3,4,5]),('without_month',[0,1,2,3])]:
        model=RandomForestRegressor(n_estimators=150,max_depth=8,random_state=42,n_jobs=2)
        X={s:scaled[s][:,:,idx].reshape(len(z['X_'+s]),-1) for s in scaled}
        start=time.perf_counter();model.fit(X['train'],z['y_train']);elapsed=time.perf_counter()-start
        for split in X:
            p=model.predict(X[split]);rows.append(dict(variant=variant,split=split,fit_seconds=elapsed,**score(z['y_'+split],p)))
        print('ABLATION',variant,flush=True)
    pd.DataFrame(rows).to_csv(OUT/'ablations.csv',index=False)
    (OUT/'supplement_protocol.json').write_text(json.dumps(dict(input_manifest=m,
        seasonal='Same parcel previous-year same month; unavailable values fall back to global calendar-month climatology fitted on non-held-out parcels through February 2024 only.',
        ablation='RandomForest, fixed primary config 150 trees/depth 8/seed42; identical samples, no retuning.',
        seeds=[42,7,21],primary_epoch_caps=[50,100,150],repeat_epoch_caps=[50],
        warning='Retrospective 2025 results, not a new untouched test.'),indent=2))

def main():
    if not (OUT/'supplement_protocol.json').exists():supplements()
    for seed in [7,21]:
        name=f'article_enriched_seed{seed}_20261205'
        run=ROOT/'outputs/benchmarks'/name
        if not (run/'comparison.csv').exists():
            subprocess.run([sys.executable,str(ROOT/'tools/run_multidataset_benchmark.py'),'--run',name,
                '--tasks','sentinel_ndvi','--seed',str(seed),'--epoch-caps','50'],cwd=ROOT,check=True)
        subprocess.run([sys.executable,str(ROOT/'tools/verify_multisource_results.py'),'--run',name],cwd=ROOT,check=True)
    rows=[]
    models=['Baseline','RandomForest','XGBoost','LightGBM','LSTM_50','GRU_50','CNN-LSTM_50']
    for seed,folder in [(42,PRIMARY),(7,ROOT/'outputs/benchmarks/article_enriched_seed7_20261205'),(21,ROOT/'outputs/benchmarks/article_enriched_seed21_20261205')]:
        d=pd.read_csv(folder/'comparison.csv');d=d[d.model.isin(models)].copy();d['seed']=seed;rows.append(d)
    allrows=pd.concat(rows,ignore_index=True);allrows.to_csv(OUT/'all_seeds.csv',index=False)
    summary=allrows.groupby(['model','split'])[['mae','rmse','r2']].agg(['mean','std'])
    summary.columns=['_'.join(c) for c in summary.columns];summary.reset_index().to_csv(OUT/'multiseed_summary.csv',index=False)
    (OUT/'completed.json').write_text(json.dumps(dict(status='complete',seeds=[42,7,21])))
    print('ARTICLE SUPPLEMENTS COMPLETE',flush=True)

if __name__=='__main__':main()

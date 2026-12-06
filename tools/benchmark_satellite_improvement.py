"""Controlled retrospective comparison: same spatial groups, boundaries and common targets.

Final comparison repeated across three seeds; two rolling historical folds use
seed 42. Epoch budget fixed at 50 for this reliability audit (full notebook keeps
50/100/150). No promise of improved accuracy; dataset gains are reported separately.
"""
from pathlib import Path
import contextlib,json,sys,argparse,re
import pandas as pd
import numpy as np
import run_multidataset_benchmark as runner

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs/dataset_improvement'

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--original-only',action='store_true');args=parser.parse_args()
    if args.original_only:
        from prepare_improved_satellite import spatial_partition,build
        partition=spatial_partition()
        original=pd.read_csv(ROOT/'data/processed/sentinel_history_2021_2025/monthly_history.csv')
        for fold,t,v,e in [('final','2024-06-01','2025-03-01','2025-12-01'),
                           ('rolling_2023','2022-12-01','2023-06-01','2023-12-01'),
                           ('rolling_2024','2023-12-01','2024-06-01','2024-12-01')]:
            folder=ROOT/'data/processed/satellite_reliability_v2/original'/fold
            m=build(original,partition,folder/'sentinel_ndvi',t,v,e,'original')
            (folder/'suite_manifest.json').write_text(json.dumps([m],indent=2,ensure_ascii=False),encoding='utf-8')
    else:
        verified=json.loads((OUT/'verification_v2.json').read_text(encoding='utf-8'))
        assert verified['status']=='verified'
    experiments=[]
    tasks=[(fold,seed) for fold in ['final','rolling_2023','rolling_2024'] for seed in ([42,7,21] if fold=='final' else [42])]
    for fold,seed in tasks:
        for source in (['original'] if args.original_only else ['original','enriched']):
            name=f'reliability_v2_{source}_{fold}_seed{seed}'
            data=f'data/processed/satellite_reliability_v2/{source}/{fold}'
            dest=ROOT/'outputs/benchmarks'/name
            if (dest/'comparison.csv').exists():
                prior=json.loads((dest/'protocol.json').read_text(encoding='utf-8'))
                current=json.loads((ROOT/data/'suite_manifest.json').read_text(encoding='utf-8'))
                assert prior['datasets']==current and prior['seed']==seed and prior['epoch_caps']==[50], 'Existing audit differs; choose a new run version'
            if not (dest/'comparison.csv').exists():
                sys.argv=['benchmark','--run',name,'--data-dir',data,'--seed',str(seed),'--epoch-caps','50']
                with (OUT/f'{name}.log').open('w',encoding='utf-8') as log,contextlib.redirect_stdout(log):runner.main()
            experiments.append(dict(source=source,fold=fold,seed=seed,path=dest))
            print('DONE',name,flush=True)
    if args.original_only:return
    results=[]
    for fold,seed in tasks:
        paths={e['source']:e['path'] for e in experiments if e['fold']==fold and e['seed']==seed}
        for split in ['test','independent']:
            for model in ['Baseline','RandomForest','XGBoost','LightGBM','LSTM_50','GRU_50','CNN-LSTM_50']:
                frames={s:pd.read_csv(p/'sentinel_ndvi'/f'{model}_{split}_predictions.csv') for s,p in paths.items()}
                a=frames['original'];b=frames['enriched']
                shared=a[['unit','target_time']].merge(b[['unit','target_time']],on=['unit','target_time'],validate='one_to_one')
                for source,d in frames.items():
                    d=d.merge(shared,on=['unit','target_time'],validate='one_to_one')
                    y=d.observed.to_numpy();p=d.predicted.to_numpy()
                    results.append(dict(fold=fold,seed=seed,split=split,model=model,source=source,n=len(d),
                        mae=float(np.abs(y-p).mean()),rmse=float(np.mean((y-p)**2)**.5),
                        r2=float(1-np.sum((y-p)**2)/np.sum((y-y.mean())**2))))
    table=pd.DataFrame(results);table.to_csv(OUT/'controlled_comparison.csv',index=False)
    # Baseline on shared targets should be invariant: existing measurements are untouched.
    baseline=table[table.model.eq('Baseline')].pivot(index=['fold','seed','split'],columns='source',values='rmse')
    assert np.allclose(baseline.original,baseline.enriched,atol=1e-7)
    summary=table.groupby(['fold','split','model','source']).agg(rmse_mean=('rmse','mean'),rmse_std=('rmse','std'),n_common=('n','first')).reset_index()
    summary.to_csv(OUT/'reliability_summary.csv',index=False)
    selected=[]
    for e in experiments:
        winner=pd.read_csv(e['path']/'validation_selected_models.csv').iloc[0]
        score=table[(table.source==e['source'])&(table.fold==e['fold'])&(table.seed==e['seed'])&(table.model==winner.selected_model)]
        for row in score.itertuples():
            selected.append(dict(source=e['source'],fold=e['fold'],seed=e['seed'],model=winner.selected_model,
                validation_objective=winner.validation_objective,split=row.split,n=row.n,rmse=row.rmse,mae=row.mae,r2=row.r2))
    pd.DataFrame(selected).to_csv(OUT/'validation_selected_comparison.csv',index=False)
    report=dict(status='completed',runs=len(experiments),
        note='Retrospective on previously viewed years; 3 final seeds, 2 rolling folds. Common targets only. No superiority assumed.',
        experiments=[{**e,'path':str(e['path'].relative_to(ROOT))} for e in experiments])
    for e in experiments:
        path=e['path']/'rapport.html'
        text=path.read_text(encoding='utf-8')
        text=re.sub(r'<h2>Interprétation scientifique pour OliveSmart</h2>.*?</p>',
            '<h2>Interprétation scientifique pour OliveSmart</h2><p>Audit de prévision NDVI uniquement. '
            'Comparer les versions sur les cibles communes dans outputs/dataset_improvement/rapport.html. '
            'Les dates déjà consultées restent rétrospectives ; aucun diagnostic de stress hydrique n’est validé.</p>',text,flags=re.S)
        path.write_text(text,encoding='utf-8')
    (OUT/'benchmark_status.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(summary.to_string(index=False))

if __name__=='__main__':main()

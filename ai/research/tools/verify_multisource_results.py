"""Recompute metrics from exported predictions, independently of training imports."""
from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument('--run',default='multisource_fields_20261205')
args=parser.parse_args()
p=ROOT/'outputs/benchmarks'/args.run
d=pd.read_csv(p/'comparison.csv')
assert not d.duplicated(['dataset','model','split']).any()
for row in d[d.split.isin(['test','independent'])].itertuples():
    pred=pd.read_csv(p/row.dataset/f'{row.model}_{row.split}_predictions.csv')
    y=pred.observed.to_numpy();f=pred.predicted.to_numpy()
    assert len(y)==row.n
    if row.dataset=='drought_irrigation':
        probability=pred[[f'probability_{k}' for k in range(4)]].to_numpy()
        assert np.isfinite(probability).all() and (probability>=0).all()
        assert np.allclose(probability.sum(axis=1),1,atol=1e-5)
        assert np.array_equal(probability.argmax(axis=1),f)
        cm=np.zeros((4,4),dtype=int)
        np.add.at(cm,(y.astype(int),f.astype(int)),1)
        saved=pd.read_csv(p/row.dataset/f'{row.model}_{row.split}_confusion.csv',index_col=0).to_numpy()
        assert np.array_equal(cm,saved)
        precision=np.divide(cm.diagonal(),cm.sum(axis=0),out=np.zeros(4),where=cm.sum(axis=0)>0)
        recall=np.divide(cm.diagonal(),cm.sum(axis=1),out=np.zeros(4),where=cm.sum(axis=1)>0)
        f1=np.divide(2*precision*recall,precision+recall,out=np.zeros(4),where=(precision+recall)>0)
        assert np.isclose((y==f).mean(),row.accuracy)
        assert np.isclose(precision.mean(),row.precision_macro)
        assert np.isclose(recall.mean(),row.recall_macro)
        assert np.isclose(f1.mean(),row.f1_macro)
    else:
        assert np.isclose(np.abs(y-f).mean(),row.mae,rtol=1e-5)
        assert np.isclose(np.sqrt(np.mean((y-f)**2)),row.rmse,rtol=1e-5)
        assert np.isclose(1-np.sum((y-f)**2)/np.sum((y-y.mean())**2),row.r2,rtol=1e-4,atol=1e-5)
for winner in pd.read_csv(p/'validation_selected_models.csv').itertuples():
    val=d[d.dataset.eq(winner.dataset)&d.split.eq('validation')]
    assert val.loc[val.validation_objective.idxmin(),'model']==winner.selected_model
summary=dict(status='verified',prediction_files_checked=int(d.split.isin(['test','independent']).sum()),
    result_rows=len(d),trial_count=len(pd.read_csv(p/'hyperparameter_trials.csv')),
    limits=['Predictions and metrics verified; this does not validate a physiological stress diagnosis.']+
        (['Small Fes test; treatment labels are not physiological stress labels.'] if 'drought_irrigation' in set(d.dataset) else [])+
        (['OLEA-PRED is a cross-sectional association; sequential DL not applicable.'] if 'olea_yield' in set(d.dataset) else []))
(p/'verification.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
print(summary)

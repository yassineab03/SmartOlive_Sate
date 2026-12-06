"""Figures and descriptive NDVI-bin confusion matrices from recorded predictions."""
from pathlib import Path
import json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.metrics import confusion_matrix,accuracy_score,precision_recall_fscore_support

ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'outputs/benchmarks/sentinel_2021_2025_20261103_140650'
OUT=ROOT/'tmp/pdfs/satellite_140650';OUT.mkdir(parents=True,exist_ok=True)
models=['Baseline','RandomForest','XGBoost','LightGBM','LSTM_50','GRU_50','CNN-LSTM_50']
names=['Persistance','Random Forest','XGBoost','LightGBM','LSTM','GRU','CNN-LSTM']
colors=['#929c96']+['#397866']*3+['#b18b3a']*3
d=pd.read_csv(RUN/'comparison.csv')
fig,axes=plt.subplots(1,2,figsize=(10,3.6),sharey=True)
for ax,split,title in zip(axes,['test','independent'],['Test temporel (1 340 exemples)','Test spatial (338 exemples)']):
    v=d[d.split.eq(split)].set_index('model').loc[models]
    ax.barh(names,v.rmse,color=colors);ax.invert_yaxis();ax.set(title=title,xlabel='RMSE du NDVI (plus faible = mieux)')
    ax.set_xlim(0,.09);ax.grid(axis='x',alpha=.2)
fig.tight_layout();fig.savefig(OUT/'rmse.png',dpi=180);plt.close(fig)
fig,axes=plt.subplots(1,3,figsize=(11,3))
for ax,model in zip(axes,['LSTM_50','GRU_50','CNN-LSTM_50']):
    h=pd.read_csv(RUN/'sentinel_ndvi'/f'{model}_history.csv')
    ax.plot(h.epoch,h.train_loss,label='Train',color='#397866')
    ax.plot(h.epoch,h.validation_loss,label='Validation',color='#b18b3a')
    best=int(d[d.model.eq(model)].best_epoch.iloc[0]);ax.axvline(best,color='gray',ls='--')
    ax.set(title=f'{model} | meilleur état : {best}',xlabel='Époque',ylabel='MSE standardisée');ax.legend(fontsize=8)
fig.tight_layout();fig.savefig(OUT/'learning.png',dpi=180);plt.close(fig)
rows=[];matrices={}
for model in models:
    for split in ['test','independent']:
        p=pd.read_csv(RUN/'sentinel_ndvi'/f'{model}_{split}_predictions.csv')
        actual=np.digitize(p.observed,[.3,.6]);pred=np.digitize(p.predicted,[.3,.6])
        cm=confusion_matrix(actual,pred,labels=[0,1,2])
        precision,recall,f1,_=precision_recall_fscore_support(actual,pred,labels=[0,1,2],average='macro',zero_division=0)
        rows.append(dict(model=model,split=split,n=len(p),accuracy=accuracy_score(actual,pred),precision_macro=precision,recall_macro=recall,f1_macro=f1))
        matrices[model+'_'+split]=cm.tolist()
        if model=='CNN-LSTM_50':
            fig,ax=plt.subplots(figsize=(4.5,3.3))
            ax.imshow(cm,cmap='Greens')
            for i in range(3):
                for j in range(3):
                    ax.text(j,i,str(cm[i,j]),ha='center',va='center',color='white' if cm[i,j]>cm.max()/2 else '#173b30',fontsize=12)
            labels=['< 0,30','0,30 à < 0,60','≥ 0,60']
            ax.set_xticks(range(3),labels,fontsize=8);ax.set_yticks(range(3),labels,fontsize=8)
            ax.set(xlabel='Classe NDVI prédite',ylabel='Classe NDVI observée',title='CNN-LSTM | '+('temporel' if split=='test' else 'spatial'))
            fig.tight_layout();fig.savefig(OUT/f'confusion_{split}.png',dpi=180);plt.close(fig)
pd.DataFrame(rows).to_csv(OUT/'ndvi_bin_metrics.csv',index=False)
(OUT/'matrices.json').write_text(json.dumps(dict(thresholds=[.3,.6],matrices=matrices),indent=2))
print(pd.DataFrame(rows).to_string(index=False))

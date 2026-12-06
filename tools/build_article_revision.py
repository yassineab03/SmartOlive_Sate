"""Build self-contained IEEE LaTeX and original figures from frozen CSV results."""
from pathlib import Path
import json, hashlib, shutil, re
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/article_IEEE_20261205'
FIG=OUT/'figures';DATA=OUT/'supporting_data'
PRIMARY=ROOT/'outputs/benchmarks/sentinel_enriched_active_20261205'
SUP=ROOT/'outputs/article_revision_20261205'
INPUT=ROOT/'data/processed/multidataset/sentinel_ndvi'
MODELS=['Baseline','RandomForest','XGBoost','LightGBM','LSTM_50','GRU_50','CNN-LSTM_50']
LABEL={'Baseline':'Persistence','RandomForest':'Random Forest','XGBoost':'XGBoost','LightGBM':'LightGBM',
       'LSTM_50':'LSTM','GRU_50':'GRU','CNN-LSTM_50':'CNN-LSTM',
       'MonthlyClimatology':'Monthly climatology','SeasonalPersistence':'Seasonal persistence'}
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':9,'axes.spines.top':False,
                     'axes.spines.right':False,'savefig.dpi':300,'axes.titlesize':10,
                     'axes.labelsize':9,'legend.fontsize':8})

def save(fig,name):
    fig.savefig(FIG/(name+'.png'),bbox_inches='tight',facecolor='white',dpi=300)
    plt.close(fig)

def metric(g):
    e=g.predicted.to_numpy()-g.observed.to_numpy();y=g.observed.to_numpy()
    return pd.Series(dict(n=len(g),mae=np.abs(e).mean(),rmse=np.sqrt((e**2).mean()),
        r2=1-(e**2).sum()/((y-y.mean())**2).sum() if len(y)>1 and np.var(y)>0 else np.nan,bias=e.mean()))

def figures(d):
    hist=pd.read_csv(ROOT/'data/processed/sentinel_enriched_2020_2025/monthly_history.csv')
    # True temporal availability, not a heatmap of spectral bands.
    regions=sorted(hist.region.unique());months=sorted(hist.month.unique())
    cov=hist.groupby(['region','month']).accepted.mean().unstack().reindex(index=regions,columns=months)*100
    fig,ax=plt.subplots(figsize=(3.45,1.3));im=ax.imshow(cov,aspect='auto',vmin=0,vmax=100,cmap='YlGn')
    ax.set_yticks(range(len(regions)),regions);ax.set_xticks(np.arange(0,72,12),[x[:4] for x in months[::12]])
    ax.tick_params(labelsize=7,pad=1);ax.set_xlabel('Calendar year (monthly cells)',fontsize=7,labelpad=2)
    ax.set_title('Valid parcel-month coverage (%)',fontsize=8,pad=3)
    cb=fig.colorbar(im,ax=ax,pad=.02,ticks=[0,50,100]);cb.ax.tick_params(labelsize=6,pad=1)
    fig.tight_layout(pad=.25);save(fig,'fig01_temporal_coverage')
    cov.to_csv(DATA/'temporal_coverage_by_region.csv')
    fig,ax=plt.subplots(figsize=(3.45,1.25));ax.axis('off')
    boxes=[('Sentinel-2 L2A\n2020-2025',.01,.68),('B4 / B8 + SCL\nquality mask',.35,.68),
           ('Monthly parcel\nNDVI / SAVI',.69,.68),('6-month inputs\nnext-month NDVI',.01,.05),
           ('Chronological +\nspatial separation',.35,.05),('Train-only scaling\nmodels + metrics',.69,.05)]
    for text,x,y in boxes:
        ax.add_patch(FancyBboxPatch((x,y),.29,.28,boxstyle='round,pad=.008',facecolor='#edf5f1',edgecolor='#33604d',lw=.7))
        ax.text(x+.145,y+.14,text,ha='center',va='center',fontsize=7)
    for y in [.82,.19]:
        for x in [.305,.645]:ax.annotate('',xy=(x+.038,y),xytext=(x,y),arrowprops=dict(arrowstyle='->',lw=.7))
    ax.plot([.835,.835,.155,.155],[.67,.50,.50,.39],color='#33604d',lw=.7)
    ax.annotate('',xy=(.155,.34),xytext=(.155,.40),arrowprops=dict(arrowstyle='->',lw=.7))
    fig.tight_layout(pad=.25);save(fig,'fig02_pipeline')
    z=np.load(INPUT/'samples.npz');variance=float(np.var(z['y_train'].astype(np.float64)))
    fig,axes=plt.subplots(1,3,figsize=(7.1,1.7),sharey=True)
    for ax,model in zip(axes,MODELS[-3:]):
        h=pd.read_csv(PRIMARY/'sentinel_ndvi'/f'{model}_history.csv')
        row=d[(d.model.eq(model)) & d.split.eq('test')].iloc[0]
        for col,label,color in [('train_loss','Training','#34765c'),('validation_loss','Validation','#c26b34')]:
            ax.plot(h.epoch,h[col]*variance,label=label,color=color,lw=1.3)
        ax.axvline(row.best_epoch,color='#555',ls='--',lw=.8,label='Restored epoch')
        ax.set(title=f'{LABEL[model]} (best {int(row.best_epoch)})',xlabel='Epoch',xlim=(1,len(h)))
        ax.grid(alpha=.2)
        h.to_csv(DATA/f'{model}_learning_history.csv',index=False)
    axes[0].set_ylabel('NDVI mean squared error');axes[-1].legend(fontsize=6)
    fig.tight_layout();save(fig,'fig03_learning_curves')
    frames={s:pd.read_csv(PRIMARY/'sentinel_ndvi'/f'GRU_50_{s}_predictions.csv') for s in ['test','independent']}
    fig,axes=plt.subplots(2,2,figsize=(7.1,4.05))
    for j,(split,f) in enumerate(frames.items()):
        v=metric(f);ax=axes[0,j]
        ax.hexbin(f.observed,f.predicted,gridsize=45,mincnt=1,cmap='YlGnBu',bins='log')
        lim=(min(f.observed.min(),f.predicted.min())-.02,max(f.observed.max(),f.predicted.max())+.02)
        ax.plot(lim,lim,'k--',lw=.9);ax.set(xlim=lim,ylim=lim,xlabel='Observed NDVI',ylabel='Predicted NDVI',
            title=('Temporal test' if split=='test' else 'Spatial holdout')+f' | GRU | n={len(f):,}')
        ax.text(.04,.94,f'RMSE {v.rmse:.5f}; $R^2$ {v.r2:.3f}',transform=ax.transAxes,va='top',fontsize=7)
        # Deterministic display example selected by ID, never by prediction quality.
        unit=sorted(f.unit.unique())[0];g=f[f.unit.eq(unit)].sort_values('target_time')
        ax=axes[1,j];t=pd.to_datetime(g.target_time)
        ax.plot(t,g.observed,'o-',label='Observed',ms=3,color='#34765c')
        ax.plot(t,g.predicted,'s--',label='GRU forecast',ms=3,color='#c26b34')
        ax.set(title=f'Example: {unit}',ylabel='NDVI');ax.tick_params(axis='x',rotation=45,labelsize=7)
        ax.xaxis.set_major_locator(matplotlib.dates.MonthLocator(interval=2));ax.xaxis.set_major_formatter(matplotlib.dates.DateFormatter('%b %Y'))
        ax.legend(fontsize=6);ax.grid(alpha=.2)
        f.to_csv(DATA/f'GRU_50_{split}_predictions.csv',index=False)
    fig.tight_layout();save(fig,'fig04_gru_predictions')
    season_map={12:'DJF',1:'DJF',2:'DJF',3:'MAM',4:'MAM',5:'MAM',6:'JJA',7:'JJA',8:'JJA',9:'SON',10:'SON',11:'SON'}
    byseason=[];bybin=[];byparcel=[];cms={}
    bins=['<0.30','0.30-0.60','>=0.60']
    for split,f in frames.items():
        f['season']=pd.to_datetime(f.target_time).dt.month.map(season_map)
        f['ndvi_bin']=pd.cut(f.observed,[-np.inf,.3,.6,np.inf],right=False,labels=bins)
        for key,dest in [('season',byseason),('ndvi_bin',bybin),('unit',byparcel)]:
            for name,g in f.groupby(key,observed=True):dest.append(dict(split=split,group=str(name),**metric(g).to_dict()))
        y=np.digitize(f.observed,[.3,.6]);p=np.digitize(f.predicted,[.3,.6]);cm=np.zeros((3,3),dtype=int)
        np.add.at(cm,(y,p),1);assert cm.sum()==len(f);cms[split]=cm
        pd.DataFrame(cm,index=bins,columns=bins).to_csv(DATA/f'GRU_{split}_confusion.csv')
    seasons=pd.DataFrame(byseason);levels=pd.DataFrame(bybin);parcels=pd.DataFrame(byparcel)
    for name,frame in [('errors_by_season',seasons),('errors_by_ndvi',levels),('errors_by_parcel',parcels)]:frame.to_csv(DATA/(name+'.csv'),index=False)
    fig,axes=plt.subplots(1,3,figsize=(7.1,2.05))
    colors={'test':'#34765c','independent':'#5185b5'}
    for split in frames:
        label='Temporal' if split=='test' else 'Spatial';color=colors[split]
        s=seasons[seasons.split.eq(split)].set_index('group').reindex(['DJF','MAM','JJA','SON'])
        axes[0].plot(range(4),s.rmse,'o-',label=label,color=color,ms=3)
        b=levels[levels.split.eq(split)].set_index('group').reindex(bins)
        axes[1].plot(range(3),b.bias,'o-',label=label,color=color,ms=3)
        pp=parcels[parcels.split.eq(split)].rmse.sort_values().to_numpy()
        axes[2].plot(pp,np.arange(1,len(pp)+1)/len(pp),label=label,color=color)
    axes[0].set(xticks=range(4),xticklabels=['DJF','MAM','JJA','SON'],ylabel='RMSE',title='GRU: season of target')
    axes[1].axhline(0,color='gray',lw=.7);axes[1].set(xticks=range(3),xticklabels=bins,ylabel='Mean(predicted - observed)',title='GRU: NDVI-level bias')
    axes[1].tick_params(axis='x',labelsize=7)
    axes[2].set(xlabel='Parcel RMSE',ylabel='Cumulative proportion',title='GRU: error across parcels')
    for ax in axes:ax.grid(alpha=.2)
    axes[0].legend(fontsize=6);fig.tight_layout();save(fig,'fig05_error_analysis')
    fig,axes=plt.subplots(1,2,figsize=(7.1,2.4))
    classification=[]
    for ax,(split,cm) in zip(axes,cms.items()):
        ax.imshow(cm,cmap='Blues',vmin=0,vmax=max(x.max() for x in cms.values()))
        for i in range(3):
            for j in range(3):ax.text(j,i,str(cm[i,j]),ha='center',va='center',fontsize=10,color='white' if cm[i,j]>max(x.max() for x in cms.values())*.55 else 'black')
        ax.set(xticks=range(3),xticklabels=bins,yticks=range(3),yticklabels=bins,xlabel='Predicted NDVI interval',ylabel='Observed NDVI interval',
            title=('Temporal test' if split=='test' else 'Spatial holdout')+f' | GRU | n={cm.sum():,}')
        ax.tick_params(axis='x',labelsize=8,labelrotation=15)
        ax.tick_params(axis='y',labelsize=8)
        pr=np.divide(cm.diagonal(),cm.sum(0),out=np.zeros(3),where=cm.sum(0)>0)
        rec=np.divide(cm.diagonal(),cm.sum(1),out=np.zeros(3),where=cm.sum(1)>0)
        f1=np.divide(2*pr*rec,pr+rec,out=np.zeros(3),where=(pr+rec)>0)
        classification.append(dict(split=split,n=int(cm.sum()),accuracy=cm.trace()/cm.sum(),precision_macro=pr.mean(),recall_macro=rec.mean(),f1_macro=f1.mean()))
    fig.tight_layout();save(fig,'fig06_ndvi_confusion')
    pd.DataFrame(classification).to_csv(DATA/'descriptive_interval_metrics.csv',index=False)
    return seasons,levels

def main():
    FIG.mkdir(parents=True,exist_ok=True);DATA.mkdir(exist_ok=True)
    d=pd.read_csv(PRIMARY/'comparison.csv');d=d[d.model.isin(MODELS)]
    seasons,levels=figures(d)
    extra=pd.read_csv(SUP/'seasonal_baselines.csv')
    allmetrics=pd.concat([d,extra],ignore_index=True)
    lines=[]
    for model in MODELS+['SeasonalPersistence','MonthlyClimatology']:
        cells=[LABEL[model]]
        for split in ['validation','test','independent']:
            r=allmetrics[allmetrics.model.eq(model)&allmetrics.split.eq(split)].iloc[0]
            cells += [f'{r.mae:.5f}',f'{r.rmse:.5f}',f'{r.r2:.3f}']
        lines.append(' & '.join(cells)+r' \\')
    params=[]
    for model in MODELS[1:]:
        r=d[d.model.eq(model)&d.split.eq('test')].iloc[0];p=json.loads(r.params)
        cfg=(f'depth {p["max_depth"]}'+(f', lr {p["learning_rate"]}' if 'learning_rate' in p else '')) if '_50' not in model else f'h={p["hidden"]}, lr={p["lr"]}'
        epoch='--' if pd.isna(r.best_epoch) else f'{int(r.best_epoch)}/{int(r.epochs_run)}'
        params.append(f'{LABEL[model]} & {cfg} & {epoch} & {r.fit_seconds:.2f} & {r.search_seconds:.2f} & {r.inference_ms_per_sample*1000:.2f}'+r' \\')
    tokens={'@RESULTS@':'\n'.join(lines),'@CONFIGS@':'\n'.join(params)}
    if (SUP/'multiseed_summary.csv').exists():
        seeds=pd.read_csv(SUP/'multiseed_summary.csv');rows=[]
        for model in MODELS[1:]:
            cells=[LABEL[model]]
            for split in ['validation','test','independent']:
                r=seeds[seeds.model.eq(model)&seeds.split.eq(split)].iloc[0]
                cells.append(f'${r.rmse_mean:.5f}\\pm{r.rmse_std:.5f}$')
            rows.append(' & '.join(cells)+r' \\')
        tokens['@SEEDS@']='\n'.join(rows)
        shutil.copy2(SUP/'all_seeds.csv',DATA/'all_seeds.csv');shutil.copy2(SUP/'multiseed_summary.csv',DATA/'multiseed_summary.csv')
    else:tokens['@SEEDS@']=r'\multicolumn{4}{c}{Repeated runs still being computed.} \\'
    abl=pd.read_csv(SUP/'ablations.csv');rows=[]
    for name in ['Full RF','without_SAVI','without_month']:
        cells=[{'without_SAVI':'Without SAVI','without_month':'Without month'}.get(name,name)]
        for split in ['validation','test','independent']:
            r=d[d.model.eq('RandomForest')&d.split.eq(split)].iloc[0] if name=='Full RF' else abl[abl.variant.eq(name)&abl.split.eq(split)].iloc[0]
            cells.append(f'{r.rmse:.5f}')
        rows.append(' & '.join(cells)+r' \\')
    tokens['@ABLATION@']='\n'.join(rows)
    for split,short in [('test','TEMP'),('independent','SPAT')]:
        r=levels[levels.split.eq(split)&levels.group.eq('>=0.60')].iloc[0]
        tokens[f'@HIGH_{short}@']=f'{r.bias:.4f}'
        tokens[f'@HIGH_N_{short}@']=str(int(r.n))
    # Include all low and high seasons numerically for a reproducible interpretation.
    rows=[]
    for name in ['DJF','MAM','JJA','SON']:
        a=seasons[seasons.split.eq('test')&seasons.group.eq(name)].iloc[0]
        b=seasons[seasons.split.eq('independent')&seasons.group.eq(name)].iloc[0]
        rows.append(f'{name} & {int(a.n)} & {a.rmse:.5f} & {int(b.n)} & {b.rmse:.5f}'+r' \\')
    tokens['@SEASONS@']='\n'.join(rows)
    source=(ROOT/'tools/article_ieee_template.tex').read_text(encoding='utf-8')
    for key,value in tokens.items():source=source.replace(key,value)
    assert not re.search(r'@[A-Z_]+@',source)
    (OUT/'article.tex').write_text(source,encoding='utf-8')
    for origin,dest in [(PRIMARY/'comparison.csv','primary_comparison.csv'),(PRIMARY/'hyperparameter_trials.csv','primary_trials.csv'),
        (PRIMARY/'protocol.json','primary_protocol.json'),(INPUT/'manifest.json','input_manifest.json'),
        (SUP/'seasonal_baselines.csv','seasonal_baselines.csv'),(SUP/'ablations.csv','ablations.csv'),
        (SUP/'supplement_protocol.json','supplement_protocol.json'),
        (ROOT/'outputs/dataset_improvement/selected_pipeline_summary.csv','earlier_controlled_audit.csv')]:shutil.copy2(origin,DATA/dest)
    inventory={str(p.relative_to(OUT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(DATA.iterdir())}
    inventory.update({str(p.relative_to(OUT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(FIG.glob('*.png'))})
    (OUT/'provenance_sha256.json').write_text(json.dumps(inventory,indent=2))
    print('BUILT',OUT,flush=True)

if __name__=='__main__':main()

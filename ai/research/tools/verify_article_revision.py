"""Check article provenance, counts, seed summaries and figure inputs."""
from pathlib import Path
import json, re, hashlib
import numpy as np
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'output/article_IEEE_20261205'
SUP=ROOT/'outputs/article_revision_20261205'
PRIMARY=ROOT/'outputs/benchmarks/sentinel_enriched_active_20261205'
INPUT=ROOT/'data/processed/multidataset/sentinel_ndvi'
m=json.loads((INPUT/'manifest.json').read_text());z=np.load(INPUT/'samples.npz')
meta=pd.read_csv(INPUT/'samples.csv');source=(OUT/'article.tex').read_text(encoding='utf-8')
assert not re.search(r'@[A-Z_]+@|still being computed|ranking only|email@example',source)
for s,n in m['counts'].items():assert len(meta[meta.split.eq(s)])==len(z['y_'+s])==n
assert set(meta.loc[meta.split.eq('independent'),'spatial_group']).isdisjoint(set(meta.loc[~meta.split.eq('independent'),'spatial_group']))
assert (pd.to_datetime(meta.last_input_acquisition,utc=True,format='ISO8601')<pd.to_datetime(meta.target_acquisition,utc=True,format='ISO8601')).all()
for l,r in [('train','validation'),('validation','test')]:assert meta.loc[meta.split.eq(l),'target_time'].max()<meta.loc[meta.split.eq(r),'target_time'].min()
assets=re.findall(r'\\includegraphics\[[^\]]*\]\{([^}]+)\}',source)
assert len(assets)==6 and len(set(assets))==6
for f in assets:assert (OUT/'figures'/f).is_file()
keys=set(re.findall(r'\\bibitem\{([^}]+)\}',source))
for block in re.findall(r'\\cite\{([^}]+)\}',source):assert set(block.split(','))<=keys
labels=set(re.findall(r'\\label\{([^}]+)\}',source))
assert len(labels)==len(re.findall(r'\\label\{([^}]+)\}',source))
assert set(re.findall(r'\\ref\{([^}]+)\}',source))<=labels
for folder in [PRIMARY,ROOT/'outputs/benchmarks/article_enriched_seed7_20261205',ROOT/'outputs/benchmarks/article_enriched_seed21_20261205']:
    im=json.loads((folder/'sentinel_ndvi/input_manifest.json').read_text())
    assert im['files_sha256']==m['files_sha256']
for family in ['LSTM','GRU','CNN-LSTM']:
    for split in ['test','independent']:
        first=pd.read_csv(PRIMARY/'sentinel_ndvi'/f'{family}_50_{split}_predictions.csv')
        for cap in [100,150]:
            other=pd.read_csv(PRIMARY/'sentinel_ndvi'/f'{family}_{cap}_{split}_predictions.csv')
            assert np.array_equal(first.predicted,other.predicted)
        h=pd.read_csv(PRIMARY/'sentinel_ndvi'/f'{family}_50_history.csv');assert len(h)<=50
summ=pd.read_csv(SUP/'multiseed_summary.csv');allrows=pd.read_csv(SUP/'all_seeds.csv')
assert set(allrows.seed)=={7,21,42}
for r in summ.itertuples():
    g=allrows[allrows.model.eq(r.model)&allrows.split.eq(r.split)]
    assert len(g)==3
    for metric in ['mae','rmse','r2']:
        assert np.isclose(g[metric].mean(),getattr(r,metric+'_mean'))
        assert np.isclose(g[metric].std(ddof=1),getattr(r,metric+'_std'),atol=1e-12)
for split in ['test','independent']:
    f=pd.read_csv(OUT/'supporting_data'/f'GRU_50_{split}_predictions.csv')
    cm=pd.read_csv(OUT/'supporting_data'/f'GRU_{split}_confusion.csv',index_col=0).to_numpy()
    check=np.zeros((3,3),int);np.add.at(check,(np.digitize(f.observed,[.3,.6]),np.digitize(f.predicted,[.3,.6])),1)
    assert np.array_equal(check,cm) and cm.sum()==m['counts'][split]
    seasons=pd.read_csv(OUT/'supporting_data/errors_by_season.csv');s=seasons[seasons.split.eq(split)]
    assert s.n.sum()==len(f)
    assert np.isclose(np.sqrt(np.sum(s.n*s.rmse**2)/s.n.sum()),np.sqrt(np.mean((f.observed-f.predicted)**2)))
for f,h in json.loads((OUT/'provenance_sha256.json').read_text()).items():assert hashlib.sha256((OUT/f).read_bytes()).hexdigest()==h
summary=dict(status='verified',figures=len(assets),seeds=[7,21,42],input_counts=m['counts'],
    checked='Source hashes, seed summaries, original predictions, repeated epoch caps, temporal/spatial separation, confusion counts, figure paths, citations and labels.',
    limits='Retrospective study; supervisor e-mail still not supplied; conference-specific submission checks remain external.')
(OUT/'verification.json').write_text(json.dumps(summary,indent=2))
print(summary)

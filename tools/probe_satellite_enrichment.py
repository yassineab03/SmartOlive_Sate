"""Read-only catalogue coverage probe before choosing an enrichment source."""
from pathlib import Path
import concurrent.futures as cf
import json
import requests
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'outputs/dataset_improvement';OUT.mkdir(parents=True,exist_ok=True)
SOURCES={
    'earthsearch_c1_v1':('https://earth-search.aws.element84.com/v1/search','sentinel-2-c1-l2a'),
    'earthsearch_c1_v2':('https://earth-search.aws.element84.com/v2/search','sentinel-2-l2a'),
    'planetary_s2':('https://planetarycomputer.microsoft.com/api/stac/v1/search','sentinel-2-l2a'),
}
def probe(task):
    name,year=task;url,col=SOURCES[name]
    r=requests.get(url,params=dict(collections=col,bbox='-8.1,31.4,-7.9,31.6',
        datetime=f'{year}-01-01T00:00:00Z/{year}-12-31T23:59:59Z',limit=100),timeout=60)
    r.raise_for_status();d=r.json()
    report=dict(source=name,year=year,returned=len(d['features']),matched=d.get('numberMatched'),
                months=sorted({it['properties']['datetime'][:7] for it in d['features']}))
    if d['features']:
        (OUT/f'{name}_{year}_sample.json').write_text(json.dumps(d['features'][0],indent=2),encoding='utf-8')
    print(report,flush=True)
    return report
if __name__=='__main__':
    tasks=[(s,y) for s in SOURCES for y in [2020,2022]]
    results=[]
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        futures={pool.submit(probe,t):t for t in tasks}
        for f in cf.as_completed(futures):
            try:results.append(f.result())
            except Exception as e:results.append(dict(task=futures[f],error=str(e)))
    (OUT/'catalogue_probe.json').write_text(json.dumps(results,indent=2),encoding='utf-8')

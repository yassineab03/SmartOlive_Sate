"""Versioned real-data enrichment: 2020 C1 and missing 2022 PC S2 L2A.

Preserves baseline bytes. Reads PC calibration from product XML, never guesses
offset from date; signed URLs stay in memory. Acquisition ranking is label-free.
"""
from pathlib import Path
import argparse,concurrent.futures as cf,copy,gzip,hashlib,json
import xml.etree.ElementTree as ET
import numpy as np
import pandas as pd
import geopandas as gpd
from shapely.geometry import shape
from extend_sentinel_history import ROOT,client,extract,asset_url,atomic_json

NAME='sentinel_enriched_2020_2025'
RAW=ROOT/'data/raw'/NAME
OUT=ROOT/'data/processed'/NAME
REPORT=ROOT/'outputs/dataset_improvement'
BASE=ROOT/'data/processed/sentinel_history_2021_2025'

def search(region,group,year,provider):
    folder=RAW/'catalogues';folder.mkdir(exist_ok=True)
    path=folder/f'{provider}_{region.replace(" ","_")}_{year}.json.gz'
    if path.exists():return json.loads(gzip.decompress(path.read_bytes()))
    if provider=='planetary_computer':
        url='https://planetarycomputer.microsoft.com/api/stac/v1/search';collection='sentinel-2-l2a'
        keys=['SCL','B04','B08','product-metadata']
    else:
        url='https://earth-search.aws.element84.com/v1/search';collection='sentinel-2-c1-l2a';keys=['scl','red','nir']
    params=dict(collections=collection,bbox=','.join(map(str,group.total_bounds)),
        datetime=f'{year}-01-01T00:00:00Z/{year}-12-31T23:59:59Z',limit=100)
    s=client();items={}
    while url:
        r=s.get(url,params=params,timeout=(20,90));r.raise_for_status();data=r.json()
        for it in data['features']:
            it['assets']={k:it['assets'][k] for k in keys};it['provider']=provider
            items[it['id']]=it
        link=next((x for x in data.get('links',[]) if x['rel']=='next'),None)
        url=link['href'] if link else None;params=None
    path.write_bytes(gzip.compress(json.dumps(list(items.values())).encode()))
    print('CATALOGUE',region,year,provider,len(items),flush=True)
    return list(items.values())

def calibrated(item):
    it=copy.deepcopy(item)
    if it['provider']!='planetary_computer':return it
    folder=RAW/'calibration';folder.mkdir(exist_ok=True)
    path=folder/(it['id']+'.xml')
    if not path.exists():
        # Keep the URL unsigned on disk and in normalized STAC metadata.
        temp={'assets':{'xml':it['assets']['product-metadata']},'provider':'planetary_computer'}
        r=client().get(asset_url(temp,'xml'),timeout=(20,60));r.raise_for_status()
        ET.fromstring(r.content);path.write_bytes(r.content)
    root=ET.fromstring(path.read_bytes())
    values=[e for e in root.iter() if e.tag.split('}')[-1]=='BOA_QUANTIFICATION_VALUE']
    if len(values)!=1:raise ValueError('Missing/ambiguous BOA quantification')
    quant=float(values[0].text)
    offsets={int(e.attrib['band_id']):float(e.text) for e in root.iter() if e.tag.split('}')[-1]=='BOA_ADD_OFFSET'}
    baseline=float(it['properties']['s2:processing_baseline'])
    if baseline>=4 and not all(b in offsets for b in [3,7]):raise ValueError('Post-04 calibration offsets missing')
    assets={}
    for key,original,band in [('scl','SCL',None),('red','B04',3),('nir','B08',7)]:
        assets[key]=it['assets'][original]
        assets[key]['raster:bands']=[dict(nodata=0)] if band is None else [dict(nodata=0,scale=1/quant,offset=offsets.get(band,0)/quant)]
    it['assets']=assets
    it['calibration_xml']=str(path.relative_to(ROOT))
    it['calibration_sha256']=hashlib.sha256(path.read_bytes()).hexdigest()
    return it

def process(it,group,config):
    normalized=calibrated(it)
    result=extract(normalized,group,RAW/'patches',config)
    for row in result:
        row['provider']=it['provider'];row['processing_baseline']=it['properties'].get('s2:processing_baseline')
        row['calibration_xml']=normalized.get('calibration_xml')
        row['calibration_sha256']=normalized.get('calibration_sha256')
    return result

def finish(base,parcels,attempts,errors,config,complete):
    extras=pd.DataFrame(attempts)
    added=[]
    if not extras.empty:
        extras=extras.drop_duplicates(['parcel_id','item_id'],keep='last')
        extras=extras[extras.accepted.eq(True)].sort_values(['scene_cloud_percent','acquisition_date','item_id'])
        extras=extras.drop_duplicates(['parcel_id','month'])
        added=extras.to_dict('records')
    old_valid=base[base.accepted.eq(True)].copy()
    old_valid['provider']='earthsearch_c1_baseline'
    all_values=pd.concat([old_valid,pd.DataFrame(added)],ignore_index=True)
    all_values=all_values.drop_duplicates(['parcel_id','month'],keep='first')
    months=[f'{y}-{m:02}' for y in range(2020,2026) for m in range(1,13)]
    skeleton=pd.MultiIndex.from_product([parcels.parcel_id,months],names=['parcel_id','month']).to_frame(index=False)
    cols=['parcel_id','zone','crop_observed_at']
    skeleton=skeleton.merge(parcels[cols].rename(columns={'zone':'region'}),on='parcel_id',validate='many_to_one')
    all_values=all_values.drop(columns=['region','crop_observed_at'],errors='ignore')
    frame=skeleton.merge(all_values,on=['parcel_id','month'],how='left',validate='one_to_one')
    frame['accepted']=frame.accepted.eq(True)
    frame['status']=frame.status.fillna('missing_after_search' if complete else 'pending_or_missing')
    frame['crop_stability_verified']=False
    frame['stress_label']=np.nan
    frame.to_csv(OUT/'monthly_history.csv',index=False)
    status=dict(complete=complete,parcels=len(parcels),calendar_rows=len(frame),accepted=int(frame.accepted.sum()),
        baseline_accepted=int(base.accepted.sum()),added_valid=int(frame.accepted.sum()-base.accepted.sum()),errors=len(errors),
        source_sha256=hashlib.sha256((BASE/'monthly_history.csv').read_bytes()).hexdigest(),config=config,
        dataset_sha256=hashlib.sha256((OUT/'monthly_history.csv').read_bytes()).hexdigest())
    atomic_json(OUT/'status.json',status);atomic_json(OUT/'errors.json',errors)
    frame.assign(year=frame.month.str[:4]).groupby('year').accepted.agg(['sum','size']).to_csv(OUT/'coverage_by_year.csv')
    print('CHECKPOINT',status['accepted'],'valid /',status['added_valid'],'added /',len(errors),'errors',flush=True)

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--workers',type=int,default=8)
    ap.add_argument('--catalogue-only',action='store_true');ap.add_argument('--max-items',type=int)
    args=ap.parse_args()
    for p in [RAW,OUT,REPORT,RAW/'patches']:p.mkdir(parents=True,exist_ok=True)
    base=pd.read_csv(BASE/'monthly_history.csv')
    parcels=gpd.read_file(BASE/'parcels.geojson').reset_index(drop=True)
    parcels['zone']=parcels.zone if 'zone' in parcels else parcels.region
    existing=set(zip(base.loc[base.accepted,'parcel_id'],base.loc[base.accepted,'month']))
    jobs=[(region,g,year,provider) for region,g in parcels.groupby('zone')
          for year,provider in [(2020,'earthsearch_c1'),(2022,'planetary_computer')]]
    items={}
    with cf.ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(lambda t:search(*t),jobs):
            for it in result:items[it['id']]=it
    config=dict(version='enrichment_v1',min_parcel_pixels=9,min_valid_fraction=.6,
        max_scene_cloud=40,candidates=2,qa_classes=[4,5],baseline_sha256=hashlib.sha256((BASE/'monthly_history.csv').read_bytes()).hexdigest(),
        note='2020 C1; only missing parcel-months of 2022 filled from PC. XML calibration, no interpolation.')
    config['processing_hash']=hashlib.sha256(json.dumps(config,sort_keys=True).encode()).hexdigest()
    atomic_json(OUT/'config.json',config)
    rounds=[{},{}]
    for year in [2020,2022]:
        for month in range(1,13):
            key=f'{year}-{month:02}'
            candidates=[it for it in items.values() if it['properties']['datetime'][:7]==key and
                it['properties'].get('eo:cloud_cover') is not None and it['properties']['eo:cloud_cover']<=40]
            candidates.sort(key=lambda it:(it['properties']['eo:cloud_cover'],it['properties']['datetime'],it['id']))
            footprints={it['id']:shape(it['geometry']) for it in candidates}
            for row in parcels.itertuples():
                if (row.parcel_id,key) in existing:continue
                selected=[it for it in candidates if footprints[it['id']].covers(row.geometry)][:2]
                for rank,it in enumerate(selected):rounds[rank].setdefault(it['id'],[]).append(row.Index)
    pd.DataFrame([dict(rank=i,item_id=k,parcels=len(v)) for i,r in enumerate(rounds) for k,v in r.items()]).to_csv(OUT/'plan.csv',index=False)
    print('PLAN',sum(map(len,rounds)),'item jobs',flush=True)
    if args.catalogue_only:return
    attempts=[];errors=[];done=0;limited=False
    for rank,jobs in enumerate(rounds):
        tasks=[]
        successful={(r['parcel_id'],r['month']) for r in attempts if r['accepted']}
        for item_id,indices in jobs.items():
            m=items[item_id]['properties']['datetime'][:7]
            indices=[i for i in indices if (parcels.iloc[i].parcel_id,m) not in successful]
            if indices:tasks.append((items[item_id],parcels.iloc[indices]))
        if args.max_items is not None and len(tasks)>max(0,args.max_items-done):
            tasks=tasks[:max(0,args.max_items-done)];limited=True
        with cf.ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures={pool.submit(process,it,g,config):it for it,g in tasks}
            for f in cf.as_completed(futures):
                it=futures[f]
                try:attempts.extend(f.result())
                except Exception as e:
                    errors.append(dict(item_id=it['id'],error=type(e).__name__,detail=str(e).split('?')[0][:160]))
                done+=1
                if done%10==0:finish(base,parcels,attempts,errors,config,False)
                print('PROGRESS',done,'rank',rank,'errors',len(errors),flush=True)
    finish(base,parcels,attempts,errors,config,not limited and not errors)
    if errors:raise SystemExit(2)

if __name__=='__main__':main()

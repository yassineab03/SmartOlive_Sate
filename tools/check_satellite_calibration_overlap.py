"""Check PC reflectance conversion against same-date baseline C1 extractions."""
from pathlib import Path
import gzip,json,re
import numpy as np
import pandas as pd
import geopandas as gpd
from enrich_satellite_dataset import RAW,ROOT,OUT,calibrated,process
from extend_sentinel_history import extract

def main():
    base=pd.read_csv(ROOT/'data/processed/sentinel_history_2021_2025/monthly_history.csv')
    base=base[base.accepted & base.month.str.startswith('2022')].copy()
    base['day']=base.acquisition_date.str[:10]
    base['tile']=base.item_id.str.extract(r'T(\d{2}[A-Z]{3})_')[0]
    parcels=gpd.read_file(ROOT/'data/processed/sentinel_history_2021_2025/parcels.geojson').reset_index(drop=True)
    items={}
    for p in (RAW/'catalogues').glob('planetary_computer*.gz'):
        for it in json.loads(gzip.decompress(p.read_bytes())):items[it['id']]=it
    candidates=[]
    for it in items.values():
        props=it['properties']
        g=base[base.day.eq(props['datetime'][:10])&base.tile.eq(props['s2:mgrs_tile'])]
        if len(g) and props.get('eo:cloud_cover',100)<=40:
            candidates.append((it,g))
    candidates.sort(key=lambda t:(-len(t[1]),t[0]['id']))
    checks=[];seen=set()
    cfg=json.loads((OUT/'config.json').read_text(encoding='utf-8')) if (OUT/'config.json').exists() else dict(min_parcel_pixels=9,min_valid_fraction=.6)
    cfg['processing_hash']='calibration_overlap_v1'
    # Spread the checks across tiles and acquisition dates.
    for it,g in candidates:
        key=(it['properties']['s2:mgrs_tile'],it['properties']['datetime'][:7])
        if key in seen:continue
        seen.add(key)
        ids=g.sort_values('valid_fraction',ascending=False).parcel_id.head(8)
        selected=parcels[parcels.parcel_id.isin(ids)]
        # Geometry coverage is checked before comparing parcels.
        from shapely.geometry import shape
        selected=selected[selected.geometry.map(shape(it['geometry']).covers)]
        control=RAW/'control_patches';control.mkdir(exist_ok=True)
        rows=extract(calibrated(it),selected,control,cfg)
        pred=pd.DataFrame(rows)
        if not len(pred):continue
        pred=pred[pred.accepted]
        columns=['parcel_id','ndvi','savi','red','nir']
        joined=g[columns].merge(pred[columns],on='parcel_id',suffixes=('_c1','_pc'))
        checks.extend(joined.assign(item_id=it['id'],day=it['properties']['datetime'][:10]).to_dict('records'))
        if len(seen)>=6:break
    d=pd.DataFrame(checks)
    if len(d)<8:raise ValueError('Not enough same-date calibration controls')
    d['absolute_difference']=(d.ndvi_c1-d.ndvi_pc).abs()
    d.to_csv(ROOT/'outputs/dataset_improvement/calibration_overlap.csv',index=False)
    band_errors={c:float((d[c+'_c1']-d[c+'_pc']).abs().mean()) for c in ['savi','red','nir']}
    report=dict(pairs=len(d),scenes=int(d.item_id.nunique()),mae=float(d.absolute_difference.mean()),band_mae=band_errors,
        p95=float(d.absolute_difference.quantile(.95)),passed=bool(d.absolute_difference.mean()<.02 and d.absolute_difference.quantile(.95)<.05
            and band_errors['red']<.02 and band_errors['nir']<.03 and band_errors['savi']<.03),
        note='Cross-processing consistency, not physiological ground truth; offsets read from product XML.')
    (ROOT/'outputs/dataset_improvement/calibration_overlap.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    print(report)
    if not report['passed']:raise ValueError('Cross-provider consistency failed; do not activate enrichment')

if __name__=='__main__':main()

"""Read-only comparison of the local orchard database against actual research files.

Uses orchard's own database account via Docker. Does not modify tables or files
in research. This verification requires the complete local dataset, unlike CI.
"""
from pathlib import Path
import csv
import datetime
import hashlib
import io
import json
import math
import subprocess
from olivesmart_api import ROOT

def read_rows(query):
    command=['docker','compose','exec','-T','postgres','bash','-c',
        'PGPASSWORD="$ORCHARD_DB_PASSWORD" psql -X -h 127.0.0.1 -U "$ORCHARD_DB_USER" '
        '-d "$ORCHARD_DB" -v ON_ERROR_STOP=1 -q -c "$1"','orchard-verification',
        'COPY ('+query+') TO STDOUT WITH (FORMAT CSV, HEADER TRUE)']
    result=subprocess.run(command,cwd=ROOT,capture_output=True,encoding='utf-8',check=True)
    return list(csv.DictReader(io.StringIO(result.stdout)))

def main():
    directory=ROOT/'ai/research/data/processed'
    parcel_file=directory/'sentinel_history_2021_2025/parcels.geojson'
    observations_file=directory/'sentinel_enriched_2020_2025/monthly_history.csv'
    features=json.loads(parcel_file.read_text(encoding='utf-8'))['features']
    expected={f['properties']['parcel_id']:f for f in features}
    parcels=read_rows("SELECT p.source_id,ST_AsGeoJSON(p.geometry,15) AS geometry,p.metadata::text,s.sha256 FROM orchard_parcels p JOIN orchard_sources s ON p.source=s.id WHERE s.dataset_key='sentinel-enriched-2020-2025' AND s.status='COMPLETE'")
    assert len(parcels)==len(expected)==563
    def positions(value):
        if isinstance(value[0],(int,float)):
            return [value]
        return [point for child in value for point in positions(child)]
    for actual in parcels:
        feature=expected[actual['source_id']]
        assert json.loads(actual['metadata'])==feature['properties']
        left=positions(json.loads(actual['geometry'])['coordinates'])
        right=positions(feature['geometry']['coordinates'])
        assert len(left)==len(right)
        assert all(math.isclose(x,y,rel_tol=0,abs_tol=1e-12) for p,q in zip(left,right) for x,y in zip(p,q))
        assert actual['sha256']==hashlib.sha256(parcel_file.read_bytes()).hexdigest()
    actual_rows=read_rows("SELECT p.source_id,to_char(o.observation_month,'YYYY-MM') AS month,o.accepted,o.ndvi,o.savi,o.red,o.nir,o.valid_fraction,o.metadata::text,s.sha256 FROM orchard_observations o JOIN orchard_parcels p ON p.id=o.parcel_id JOIN orchard_sources s ON s.id=o.source WHERE s.dataset_key='sentinel-enriched-2020-2025' AND s.status='COMPLETE'")
    actual={(row['source_id'],row['month']):row for row in actual_rows}
    original=list(csv.DictReader(observations_file.open(encoding='utf-8',newline='')))
    assert len(actual)==len(original)==40536
    accepted=0
    for row in original:
        stored=actual[(row['parcel_id'],row['month'])]
        assert (stored['accepted']=='t')==(row['accepted']=='True')
        assert json.loads(stored['metadata'])==row
        for field in ['ndvi','savi','red','nir','valid_fraction']:
            left=stored[field] or None;right=row[field] or None
            assert (left is None and right is None) or (left is not None and right is not None and float(left)==float(right)),(row['parcel_id'],row['month'],field)
        accepted+=stored['accepted']=='t'
    assert accepted==40280
    digest=hashlib.sha256(observations_file.read_bytes()).hexdigest()
    assert all(row['sha256']==digest for row in actual_rows)
    result={'verifiedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'parcels':len(parcels),'calendarRows':len(original),'validObservations':accepted,
        'missingObservations':len(original)-accepted,'sourceGeometrySha256':hashlib.sha256(parcel_file.read_bytes()).hexdigest(),
        'sourceMonthlySha256':digest,'measurementsAndMetadataMatch':True,'geometryToleranceDegrees':1e-12,
        'ownershipInferred':False}
    output=ROOT/'.runtime/orchard-data-verification.json';output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))

if __name__=='__main__':main()

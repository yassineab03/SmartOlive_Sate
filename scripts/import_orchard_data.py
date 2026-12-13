"""Import verified real satellite files through admin APIs, preserving the research files.

No ownership is inferred. Re-running identical files is safe and resumes partial
imports; only finalized sources are visible to readers. Python standard library only.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import math
from olivesmart_api import Client, ROOT

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def number(value):
    if value is None or str(value).strip().lower() in ('', 'nan', 'none', 'null'):
        return None
    result = float(value)
    if not math.isfinite(result):
        raise ValueError('Non-finite source measurement')
    return result

def run_import(client, data_root, prefix='sentinel-enriched-2020-2025', batch_size=250, quiet=False):
    parcel_file = data_root / 'sentinel_history_2021_2025/parcels.geojson'
    monthly_file = data_root / 'sentinel_enriched_2020_2025/monthly_history.csv'
    status_file = monthly_file.with_name('status.json')
    status = json.loads(status_file.read_text(encoding='utf-8'))
    if not status['complete'] or status['errors'] or sha(monthly_file) != status['dataset_sha256']:
        raise ValueError('Satellite source is incomplete or its checksum differs from status.json')
    features = json.loads(parcel_file.read_text(encoding='utf-8'))['features']
    rows = list(csv.DictReader(monthly_file.open(encoding='utf-8', newline='')))
    if len(rows) != status['calendar_rows'] or len(features) != status['parcels']:
        raise ValueError('Source counts differ from status.json')
    valid = sum(row['accepted'].lower() == 'true' for row in rows)
    if valid != status['accepted']:
        raise ValueError('Accepted observation count differs from status.json')

    parcels = []
    for feature in features:
        props = feature['properties']
        parcels.append({'sourceId': props['parcel_id'], 'name': props['parcel_id'],
            'region': props['zone'], 'crop': props['tree'], 'areaHa': number(props.get('area_ha')),
            'geometry': feature['geometry'], 'metadata': props})
    observations = []
    for row in rows:
        if row['accepted'].lower() not in ('true', 'false'):
            raise ValueError('Unknown acceptance flag')
        record = {'sourceId': row['parcel_id'], 'month': row['month'],
            'accepted': row['accepted'].lower() == 'true', 'status': row['status'],
            'acquisitionDate': row['acquisition_date'] or None, 'provider': row['provider'] or None,
            'validFraction': number(row['valid_fraction']), 'metadata': row}
        for field in ('ndvi', 'savi', 'red', 'nir'):
            record[field] = number(row[field])
        observations.append(record)

    result = {}
    for kind, file, items in [('PARCELS', parcel_file, parcels), ('OBSERVATIONS', monthly_file, observations)]:
        envelope = {'datasetKey': prefix, 'fileName': file.name, 'sha256': sha(file), 'expectedRows': len(items)}
        for offset in range(0, len(items), batch_size):
            progress = client.request('POST', '/api/admin/imports/' + kind.lower(),
                                     dict(envelope, items=items[offset:offset + batch_size]))
            if not quiet and (offset == 0 or (offset // batch_size) % 10 == 0):
                print(f'{kind}: {progress["importedRows"]}/{len(items)}', flush=True)
        complete = client.request('POST', f'/api/admin/imports/{kind}/{prefix}/complete')
        if complete['status'] != 'COMPLETE' or complete['importedRows'] != len(items):
            raise ValueError('Import did not finalize with expected counts')
        result[kind] = complete
    return dict(result, validObservations=valid, missingObservations=len(rows) - valid)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--data-root', type=Path, default=ROOT / 'ai/research/data/processed')
    parser.add_argument('--dataset-key', default='sentinel-enriched-2020-2025')
    parser.add_argument('--batch-size', type=int, default=250, choices=range(1, 501), metavar='1..500')
    args = parser.parse_args()
    client = Client()
    admin = client.login_admin()
    try:
        result = run_import(client, args.data_root, args.dataset_key, args.batch_size)
        print(json.dumps(result, indent=2))
        print('Import complete. No parcel access was automatically assigned.')
    finally:
        client.request('POST', '/api/auth/logout', {'refreshToken': admin['refreshToken']}, auth=True, expected=204)

if __name__ == '__main__':
    main()

"""PostGIS integration/security tests using isolated, explicitly synthetic fixtures.

Never writes fixtures into the research dataset. Removes only its own sources,
parcels and auth accounts. Standard library only; credentials are not printed.
"""
import copy
import csv
import hashlib
import json
import secrets
import subprocess
import uuid
from pathlib import Path
from olivesmart_api import ApiError, Client, ROOT
from import_orchard_data import run_import, sha

client = Client()
key = 'test-' + uuid.uuid4().hex
fixture = ROOT / '.runtime' / ('orchard-fixture-' + uuid.uuid4().hex)
users = []
source_keys = [key, key + '-partial', key + '-invalid']
admin = None

def sql(statement, auth=False):
    prefix = 'AUTH' if auth else 'ORCHARD'
    command = ['docker', 'compose', 'exec', '-T', 'postgres', 'bash', '-c',
        f'PGPASSWORD="${prefix}_DB_PASSWORD" psql -X -h 127.0.0.1 -U "${prefix}_DB_USER" '
        f'-d "${prefix}_DB" -v ON_ERROR_STOP=1 -qAt -c "$1"', 'orchard-api-check', statement]
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()

def reject(method, path, status, body=None, token=None):
    try:
        client.request(method, path, body, token=token)
    except ApiError as error:
        assert error.status == status, f'{path}: expected {status}, got {error.status}'
        return error.body
    raise AssertionError(f'{path} unexpectedly succeeded')

def list_all(token):
    items, page = [], 0
    while True:
        result = client.request('GET', f'/api/parcels?page={page}&size=100', token=token)
        items.extend(result['items'])
        if page + 1 >= result['totalPages']:
            return items
        page += 1

try:
    admin = client.login_admin()
    admin_token = admin['accessToken']
    for role in ('FARMER', 'FARMER', 'AGRONOMIST'):
        email, password = 'orchard-check-' + uuid.uuid4().hex + '@example.test', secrets.token_hex(24)
        account = client.request('POST', '/api/auth/users', {'email': email, 'password': password,
            'displayName': 'Temporary orchard API check '+key, 'role': role}, auth=True, expected=201)
        identity = str(uuid.UUID(account['id']))
        session = client.request('POST', '/api/auth/login', {'email': email, 'password': password}, auth=True)
        users.append((identity, session['accessToken']))
        assert client.request('GET', '/api/parcels', token=session['accessToken'])['totalElements'] == 0
    first, second, agronomist = users
    accounts=client.request('GET',f'/api/auth/users?q={key}&size=1',auth=True)
    assert accounts['totalElements']==3 and accounts['totalPages']==3 and len(accounts['items'])==1
    assert set(accounts['items'][0])=={'id','email','displayName','role','enabled'}
    assert client.request('GET',f'/api/auth/users?q={key}&role=FARMER',auth=True)['totalElements']==2
    assert client.request('GET',f'/api/auth/users/{first[0]}',auth=True)['role']=='FARMER'
    for user in (first,agronomist):
        client.request('GET','/api/auth/users',auth=True,token=user[1],expected=403)

    parcel_file = fixture / 'sentinel_history_2021_2025/parcels.geojson'
    monthly_file = fixture / 'sentinel_enriched_2020_2025/monthly_history.csv'
    parcel_file.parent.mkdir(parents=True)
    monthly_file.parent.mkdir(parents=True)
    features = []
    for suffix, x in [('A', -5.0), ('B', -4.9)]:
        features.append({'type': 'Feature', 'properties': {'parcel_id': key + suffix,
            'zone': 'TEST_FIXTURE_NOT_REAL', 'tree': 'Olives', 'area_ha': 1.0,
            'evidence': 'Synthetic integration fixture, never scientific data'},
            'geometry': {'type': 'Polygon', 'coordinates': [[[x,34], [x+.001,34], [x+.001,34.001], [x,34.001], [x,34]]]}})
    parcel_file.write_text(json.dumps({'type': 'FeatureCollection', 'features': features}))
    rows = []
    for suffix, month, accepted in [('A','2024-01',True), ('A','2025-01',True), ('A','2025-02',False), ('B','2025-01',True)]:
        rows.append({'parcel_id':key+suffix,'month':month,'accepted':str(accepted),'status':'test_valid' if accepted else 'test_missing',
            'ndvi':'.4' if accepted else '', 'savi':'.3' if accepted else '', 'red':'.15' if accepted else '',
            'nir':'.35' if accepted else '', 'valid_fraction':'.95' if accepted else '',
            'acquisition_date':month+'-15T10:00:00Z' if accepted else '', 'provider':'TEST_NOT_REAL' if accepted else ''})
    with monthly_file.open('w', newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    monthly_file.with_name('status.json').write_text(json.dumps({'complete':True,'errors':0,'dataset_sha256':sha(monthly_file),'calendar_rows':4,'parcels':2,'accepted':3}))

    result = run_import(client, fixture, key, batch_size=1, quiet=True)
    replay = run_import(client, fixture, key, batch_size=2, quiet=True)
    assert result == replay
    parcels = {p['sourceId']:p for p in list_all(admin_token) if p['sourceId'].startswith(key)}
    a, b = parcels[key+'A'], parcels[key+'B']
    assert a['geometry']['type']=='MultiPolygon' and a['farmId'] is None
    assert a['availableYears']==[2024,2025]
    assert a['source']['sha256']==sha(parcel_file)
    print('OK: transactional migrations, PostGIS, source checksums and idempotent imports.')

    for parcel, user in [(a,first),(b,second),(a,agronomist)]:
        route=f'/api/admin/parcels/{parcel["id"]}/access/{user[0]}'
        client.request('PUT',route,expected=204)
        client.request('PUT',route,expected=204)
    for user, allowed in [(first,a),(second,b),(agronomist,a)]:
        page=client.request('GET','/api/parcels?page=0&size=1',token=user[1])
        assert page['totalElements']==1 and len(page['items'])==1 and page['items'][0]['id']==allowed['id']
    summaries=client.request('GET',f'/api/admin/parcels?q={key}&size=1')
    assert summaries['totalElements']==2 and summaries['totalPages']==2 and len(summaries['items'])==1
    assert set(summaries['items'][0])=={'id','sourceId','name','region'}
    assert client.request('GET',f'/api/admin/parcels?q={key}&page=1&size=1')['items'][0]['id']==b['id']
    assigned=client.request('GET',f'/api/admin/parcels?assignedTo={first[0]}&q={key}')
    assert assigned['totalElements']==1 and assigned['items'][0]['id']==a['id']
    assert client.request('GET',f'/api/admin/parcels?q={key}%25')['totalElements']==0
    for user in (first,agronomist):reject('GET','/api/admin/parcels',403,token=user[1])
    print('OK: ADMIN user search and lightweight PostGIS parcel lists, pagination and assignment filtering.')
    hidden=reject('GET',f'/api/parcels/{b["id"]}',404,token=first[1])
    unknown=reject('GET','/api/parcels/'+str(uuid.uuid4()),404,token=first[1])
    assert hidden==unknown
    reject('GET',f'/api/parcels/{b["id"]}/observations?year=2030',404,token=first[1])
    reject('PUT',f'/api/admin/parcels/{b["id"]}/access/{first[0]}',403,token=first[1])
    reject('POST','/api/admin/imports/parcels',403,{},first[1])
    reject('GET','/api/admin/imports',403,token=agronomist[1])
    reject('GET','/api/parcels?size=101',400,token=first[1])
    reject('GET','/api/parcels?page=-1',400,token=first[1])
    reject('GET',f'/api/parcels/{a["id"]}/observations?year=1900',400,token=first[1])
    reject('GET','/api/parcels/not-a-uuid',400,token=first[1])
    reject('GET','/api/parcels',401,token='invalid-jwt')
    print('OK: two farmers and one agronomist are isolated; lists, counts, detail and history obey assignments.')

    history=client.request('GET',f'/api/parcels/{a["id"]}/observations?year=2025',token=first[1])
    assert history['validCount']==1 and [row['month'] for row in history['items']]==['2025-01','2025-02']
    assert history['items'][1]['ndvi'] is None and not history['items'][1]['accepted']
    assert history['items'][0]['source']['sha256']==sha(monthly_file)
    assert client.request('GET',f'/api/parcels/{a["id"]}/observations?year=2030',token=first[1])['items']==[]
    client.request('DELETE',f'/api/admin/parcels/{a["id"]}/access/{first[0]}',expected=204)
    reject('GET',f'/api/parcels/{a["id"]}',404,token=first[1])
    assert client.request('GET','/api/parcels',token=first[1])['totalElements']==0
    assert client.request('GET',f'/api/admin/parcels?assignedTo={first[0]}&q={key}')['totalElements']==0
    print('OK: missing values remain null, year selection works and revocation takes effect immediately.')

    sample={'sourceId':key+'A','name':key+'A','region':'TEST_FIXTURE_NOT_REAL','crop':'Olives','areaHa':1.0,
            'geometry':features[0]['geometry'],'metadata':features[0]['properties']}
    envelope={'datasetKey':key,'fileName':parcel_file.name,'sha256':sha(parcel_file),'expectedRows':2,'items':[sample]}
    changed=copy.deepcopy(envelope);changed['sha256']='0'*64
    reject('POST','/api/admin/imports/parcels',409,changed)
    changed=copy.deepcopy(envelope);changed['items'][0]['name']='Changed without review'
    reject('POST','/api/admin/imports/parcels',409,changed)
    partial=copy.deepcopy(envelope);partial['datasetKey']=key+'-partial';partial['items'][0]['sourceId']=key+'PARTIAL';partial['items'][0]['name']=key+'PARTIAL'
    client.request('POST','/api/admin/imports/parcels',partial)
    reject('POST',f'/api/admin/imports/PARCELS/{key}-partial/complete',409)
    assert not any(p['sourceId']==key+'PARTIAL' for p in list_all(admin_token))
    assert client.request('GET',f'/api/admin/parcels?q={key}')['totalElements']==2
    invalid=copy.deepcopy(partial);invalid['datasetKey']=key+'-invalid'
    invalid['items'][0]['sourceId']=key+'INVALID';invalid['items'][0]['geometry']['coordinates']=[[[-5,34],[-4,35],[-4,34],[-5,35],[-5,34]]]
    valid_first=copy.deepcopy(sample);valid_first['sourceId']=key+'INVALID_GOOD';valid_first['name']=key+'INVALID_GOOD'
    invalid['items'].insert(0,valid_first)
    reject('POST','/api/admin/imports/parcels',400,invalid)
    missing=copy.deepcopy(envelope);missing['items'][0]['geometry']=None
    reject('POST','/api/admin/imports/parcels',400,missing)
    assert not any(source['datasetKey']==key+'-invalid' for source in client.request('GET','/api/admin/imports')['items'])
    print('OK: mismatched checksums/content rejected; partial imports hidden; invalid geometry rolls back its batch.')
finally:
    # Keys are generated locally above, not accepted from external input.
    keys=','.join("'"+value+"'" for value in source_keys)
    parcel_ids=f'SELECT p.id FROM orchard_parcels p JOIN orchard_sources s ON p.source=s.id WHERE s.dataset_key IN ({keys})'
    sql(f'DELETE FROM orchard_access_audit WHERE parcel_id IN ({parcel_ids}); DELETE FROM orchard_parcel_access WHERE parcel_id IN ({parcel_ids}); DELETE FROM orchard_observations WHERE source IN (SELECT id FROM orchard_sources WHERE dataset_key IN ({keys})); DELETE FROM orchard_parcels WHERE source IN (SELECT id FROM orchard_sources WHERE dataset_key IN ({keys})); DELETE FROM orchard_sources WHERE dataset_key IN ({keys})')
    for user,_ in users:
        identity=str(uuid.UUID(user))
        sql(f"DELETE FROM auth_refresh_families WHERE user_id='{identity}'; DELETE FROM auth_users WHERE id='{identity}'",auth=True)
    if admin:
        client.request('POST','/api/auth/logout',{'refreshToken':admin['refreshToken']},auth=True,expected=204)
    print('Only temporary fixture sources and test accounts removed; real research files unchanged.')

"""Opt-in real-stack recipe. Temporary accounts/results only; no scientific imports."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import json
import os
import secrets
import subprocess
import sys
import urllib.request
import urllib.error
import uuid
import time

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'scripts'))
from olivesmart_api import Client

client=Client()
BASE='http://127.0.0.1:'+client.config.get('ANALYSIS_PORT','8083')
INFERENCE='http://127.0.0.1:'+client.config.get('INFERENCE_PORT','8000')
users=[]; sessions=[]; granted=[]; admin=None
report={}

def call(method,path,body=None,token=None,status=200,base=BASE):
    headers={'Content-Type':'application/json'}
    if token:headers['Authorization']='Bearer '+token
    req=urllib.request.Request(base+path,method=method,headers=headers,
        data=json.dumps(body,allow_nan=False).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req,timeout=45) as response: actual,raw=response.status,response.read()
    except urllib.error.HTTPError as error:actual,raw=error.code,error.read()
    assert actual==status,(method,path,actual,status)
    return json.loads(raw) if raw else None

def sql(prefix,query):
    command=['docker','compose','exec','-T','postgres','bash','-c',
        f'PGPASSWORD="${prefix}_DB_PASSWORD" psql -X -h 127.0.0.1 -U "${prefix}_DB_USER" '
        f'-d "${prefix}_DB" -v ON_ERROR_STOP=1 -qAt -c "$1"','analysis-recipe',query]
    return subprocess.run(command,cwd=ROOT,check=True,capture_output=True,text=True).stdout.strip()

try:
    assert call('GET','/actuator/health')['status']=='UP'
    admin=client.login_admin()
    for role in ['FARMER','FARMER','AGRONOMIST']:
        email='analysis-check-'+uuid.uuid4().hex+'@example.test'
        password=secrets.token_hex(24)
        user=client.request('POST','/api/auth/users',dict(email=email,password=password,
            displayName='Temporary analysis recipe',role=role),auth=True,expected=201)
        users.append(str(uuid.UUID(user['id'])))
        session=client.request('POST','/api/auth/login',dict(email=email,password=password),auth=True)
        sessions.append(session)
    # Select a real parcel with the exact six valid observations needed for 2025-02.
    page=client.request('GET','/api/parcels?page=0&size=20')
    selected=None
    for parcel in page['items']:
        histories=[]
        for year in [2024,2025]:
            histories+=client.request('GET',f"/api/parcels/{parcel['id']}/observations?year={year}")['items']
        needed={'2024-08','2024-09','2024-10','2024-11','2024-12','2025-01'}
        rows=sorted([r for r in histories if r['month'] in needed],key=lambda r:r['month'])
        if len(rows)==6 and all(r['accepted'] and all(r.get(f) is not None for f in ['ndvi','savi','red','nir','acquisitionDate']) for r in rows):
            selected=parcel;break
    assert selected is not None,'No real parcel with six valid months found in first page'
    parcel_id=selected['id'];path=f'/api/parcels/{parcel_id}/forecasts'
    call('GET',path,status=401)
    for user_id in [users[0],users[2]]:
        # These users were just created: no existing assignment can be overwritten.
        client.request('PUT',f'/api/admin/parcels/{parcel_id}/access/{user_id}',expected=204)
        granted.append((parcel_id,user_id))
    first,other,agronomist=[s['accessToken'] for s in sessions]
    call('GET',path,token=other,status=404)
    body=dict(requestId=str(uuid.uuid4()),targetMonth='2025-02')
    created=call('POST',path,body,first)
    assert created['requestedBy']==users[0] and created['targetMonth']=='2025-02'
    assert len(created['inputObservations'])==len(created['inputProvenance'])==6
    assert [r['month'] for r in created['inputObservations']]==[r['month'] for r in rows]
    expected=call('POST','/predict',dict(observations=created['inputObservations']),base=INFERENCE)
    assert abs(created['predictedNdvi']-expected['predicted_ndvi'])<1e-6
    assert created['modelVersion']==expected['model_version']
    assert call('POST',path,body,first)['id']==created['id']
    call('POST',path,{**body,'targetMonth':'2025-03'},first,status=409)
    call('GET',path+'/'+created['id'],token=other,status=404)
    call('GET',path+'/'+created['id'],token=agronomist)
    call('POST',path,dict(requestId=str(uuid.uuid4()),targetMonth='2020-01'),first,status=422)
    call('GET',path+'?size=101',token=first,status=400)
    concurrent_body=dict(requestId=str(uuid.uuid4()),targetMonth='2025-02')
    with ThreadPoolExecutor(max_workers=4) as pool:
        replies=list(pool.map(lambda _:call('POST',path,concurrent_body,first),range(4)))
    assert len({r['id'] for r in replies})==1
    # Direct SQL proves a single durable row under real PostgreSQL concurrency.
    count=int(sql('ANALYSIS',f"SELECT count(*) FROM analysis_forecasts WHERE requested_by='{users[0]}' AND request_id='{concurrent_body['requestId']}'"))
    assert count==1
    listing=call('GET',path+'?size=1',token=first)
    assert listing['totalElements']>=2 and len(listing['items'])==1
    assert call('GET',path+'/'+created['id'],token=first)['id']==created['id']
    client.request('DELETE',f'/api/admin/parcels/{parcel_id}/access/{users[0]}',expected=204)
    for suffix in ['', '/'+created['id']]:call('GET',path+suffix,token=first,status=404)
    call('POST',path,body,first,status=404)
    # Persistence: restart only this service; keep databases and volumes intact.
    subprocess.run(['docker','compose','restart','analysis-service'],cwd=ROOT,check=True,capture_output=True)
    for _ in range(60):
        try:
            if call('GET','/actuator/health')['status']=='UP':break
        except (OSError,AssertionError):time.sleep(1)
    else:raise RuntimeError('Analysis health did not recover')
    persisted=call('GET',path+'/'+created['id'],token=agronomist)
    assert persisted['predictedNdvi']==created['predictedNdvi']
    assert persisted['inputObservations']==created['inputObservations']
    report=dict(status='passed',real_observations=True,forecast_target='2025-02',
        inference_abs_error=abs(created['predictedNdvi']-expected['predicted_ndvi']),
        model_version=created['modelVersion'],cross_year_window_verified=True,
        access_revocation_verified=True,users_isolated=True,concurrent_requests=4,
        concurrent_rows=count,persistence_after_restart=True)
    print(json.dumps(report,indent=2))
finally:
    # Delete only records belonging to the random test accounts created above.
    if users:
        ids=','.join("'"+str(uuid.UUID(u))+"'" for u in users)
        sql('ANALYSIS',f'DELETE FROM analysis_forecasts WHERE requested_by IN ({ids})')
    for parcel_id,user_id in granted:
        client.request('DELETE',f'/api/admin/parcels/{parcel_id}/access/{user_id}',expected=204)
        sql('ORCHARD',f"DELETE FROM orchard_access_audit WHERE user_id='{user_id}'")
    for session in sessions:
        client.request('POST','/api/auth/logout',{'refreshToken':session['refreshToken']},auth=True,expected=204)
    for user_id in users:
        sql('AUTH',f"DELETE FROM auth_refresh_families WHERE user_id='{user_id}'; DELETE FROM auth_users WHERE id='{user_id}'")
    if admin:client.request('POST','/api/auth/logout',{'refreshToken':admin['refreshToken']},auth=True,expected=204)
    print('Temporary recipe forecasts, users and assignments cleaned; scientific data unchanged.')
if report:
    (ROOT/'.runtime/analysis-recipe.json').write_text(json.dumps(report,indent=2),encoding='utf-8')

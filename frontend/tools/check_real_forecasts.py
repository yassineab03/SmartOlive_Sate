"""Opt-in real-stack recipe. Temporary accounts/results only; no scientific imports."""
from pathlib import Path
import json
import secrets
import subprocess
import sys
import uuid

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
from olivesmart_api import Client

client=Client()
users=[]; granted=[]; admin=None
report={}

def sql(prefix,query):
    command=['docker','compose','exec','-T','postgres','bash','-c',
        f'PGPASSWORD="${prefix}_DB_PASSWORD" psql -X -h 127.0.0.1 -U "${prefix}_DB_USER" '
        f'-d "${prefix}_DB" -v ON_ERROR_STOP=1 -qAt -c "$1"','analysis-recipe',query]
    return subprocess.run(command,cwd=ROOT,check=True,capture_output=True,text=True).stdout.strip()

try:
    admin=client.login_admin()
    email='forecast-check-'+uuid.uuid4().hex+'@example.test'
    password=secrets.token_hex(24)
    user=client.request('POST','/api/auth/users',dict(email=email,password=password,
        displayName='Temporary forecast integration',role='FARMER'),auth=True,expected=201)
    users.append(str(uuid.UUID(user['id'])))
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

    parcel_id=selected['id']
    client.request('PUT',f'/api/admin/parcels/{parcel_id}/access/{users[0]}',expected=204)
    granted.append((parcel_id,users[0]))
    payload=dict(email=email,password=password,userId=users[0],parcelId=parcel_id,adminToken=admin['accessToken'])
    container_name='olivesmart-real-forecast-'+uuid.uuid4().hex[:8]
    result=subprocess.run(['docker','run','--name',container_name,
        '--mount',f'type=bind,source={ROOT / "frontend/tools/real-forecast.mjs"},target=/app/real-forecast.mjs,readonly',
        '--network','container:olivesmart-frontend-1','-i','olivesmart-forecast-browser',
        'node','/app/real-forecast.mjs'],input=json.dumps(payload),capture_output=True,text=True,cwd=ROOT,timeout=240)
    if result.returncode:
        print(result.stderr[-6000:])
        raise RuntimeError('Real browser integration failed')
    report=json.loads(result.stdout.strip().splitlines()[-1])
    report['browserContainer']=container_name
    print(json.dumps(report,indent=2))
    (ROOT/'.runtime/forecast-real-recipe.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
finally:
    if users:
        ids=','.join("'"+str(uuid.UUID(u))+"'" for u in users)
        sql('ANALYSIS',f'DELETE FROM analysis_forecasts WHERE requested_by IN ({ids})')
    for parcel_id,user_id in granted:
        client.request('DELETE',f'/api/admin/parcels/{parcel_id}/access/{user_id}',expected=204)
        sql('ORCHARD',f"DELETE FROM orchard_access_audit WHERE user_id='{user_id}'")
    for user_id in users:
        sql('AUTH',f"DELETE FROM auth_refresh_families WHERE user_id='{user_id}'; DELETE FROM auth_users WHERE id='{user_id}'")
    if admin:client.request('POST','/api/auth/logout',{'refreshToken':admin['refreshToken']},auth=True,expected=204)
    print('Temporary integration accounts and forecasts cleaned.')

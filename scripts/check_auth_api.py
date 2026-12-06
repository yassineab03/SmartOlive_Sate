"""Exercise the running auth API against PostgreSQL; never print credentials/tokens.

Uses the local bootstrap account only to create temporary test accounts. Removes
those accounts afterwards. Recreates auth-service once to verify persisted keys
and refresh sessions; leaves the database volume intact.
"""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import base64
import json
import os
import secrets
import subprocess
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
settings = {}
for line in (ROOT / '.env').read_text(encoding='utf-8-sig').splitlines():
    if line.strip() and not line.lstrip().startswith('#') and '=' in line:
        key, value = line.split('=', 1)
        settings[key.strip()] = value.strip().strip('\'"')
settings.update(os.environ)
BASE = 'http://127.0.0.1:' + settings.get('AUTH_PORT', '8081')
created_users = []

def call(method, path, body=None, token=None, expected=200):
    headers = {'Content-Type': 'application/json'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    request = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None,
                                     headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            status, raw = response.status, response.read()
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read()
    if expected is not None and status != expected:
        raise AssertionError(f'{method} {path}: expected HTTP {expected}, got {status}')
    return status, json.loads(raw) if raw else None

def login(email, password):
    return call('POST', '/api/auth/login', {'email': email, 'password': password})[1]

def sql(statement):
    command = ['docker', 'compose', 'exec', '-T', 'postgres', 'bash', '-c',
               'PGPASSWORD="$AUTH_DB_PASSWORD" psql -X -h 127.0.0.1 -U "$AUTH_DB_USER" '
               '-d "$AUTH_DB" -v ON_ERROR_STOP=1 -qAt -c "$1"', 'auth-api-check', statement]
    return subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()

try:
    call('GET', '/actuator/health')
    call('GET', '/api/auth/me', expected=401)
    admin = login(settings.get('AUTH_BOOTSTRAP_ADMIN_EMAIL', 'admin@olivesmart.local'),
                  settings['AUTH_BOOTSTRAP_ADMIN_PASSWORD'])
    identity = call('GET', '/api/auth/me', token=admin['accessToken'])[1]
    assert identity['roles'] == ['ADMIN']
    for role in ['FARMER', 'AGRONOMIST']:
        email = 'api-check-' + uuid.uuid4().hex + '@example.test'
        password = secrets.token_hex(24)
        payload = {'email': email, 'displayName': 'Temporary API check', 'password': password, 'role': role}
        account = call('POST', '/api/auth/users', payload, admin['accessToken'], expected=201)[1]
        created_users.append(str(uuid.UUID(account['id'])))
        call('POST', '/api/auth/users', payload, admin['accessToken'], expected=409)
        session = login(email, password)
        actual = call('GET', '/api/auth/me', token=session['accessToken'])[1]
        assert actual['id'] == account['id'] and actual['roles'] == [role]
        call('POST', '/api/auth/users', payload, session['accessToken'], expected=403)
        call('POST', '/api/auth/login', {'email': email, 'password': 'incorrect'}, expected=401)
        if role == 'FARMER':
            farmer_email, farmer_password = email, password
    print('OK: bootstrap admin, account creation, duplicate rejection, farmer/agronomist roles and denied privilege escalation.')

    raw = login(farmer_email, farmer_password)
    claims = json.loads(base64.urlsafe_b64decode(raw['accessToken'].split('.')[1] + '=='))
    hashes = sql("SELECT token_hash FROM auth_refresh_tokens WHERE family_id = '" + str(uuid.UUID(claims['sid'])) + "'")
    import hashlib
    assert hashes == hashlib.sha256(raw['refreshToken'].encode()).hexdigest()
    assert raw['refreshToken'] not in hashes
    rotated = call('POST', '/api/auth/refresh', {'refreshToken': raw['refreshToken']})[1]
    assert rotated['refreshToken'] != raw['refreshToken']
    call('POST', '/api/auth/refresh', {'refreshToken': raw['refreshToken']}, expected=401)
    call('POST', '/api/auth/refresh', {'refreshToken': rotated['refreshToken']}, expected=401)
    print('OK: PostgreSQL stores only refresh hashes; rotation and reuse revocation work.')

    concurrent = login(farmer_email, farmer_password)
    def renew(_):
        return call('POST', '/api/auth/refresh', {'refreshToken': concurrent['refreshToken']}, expected=None)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(renew, range(2)))
    assert sorted(status for status, _ in results) == [200, 401]
    replacement = next(body for status, body in results if status == 200)
    call('POST', '/api/auth/refresh', {'refreshToken': replacement['refreshToken']}, expected=401)
    print('OK: simultaneous refresh requests serialize; replay revokes the session family.')

    stable = login(farmer_email, farmer_password)
    jwks = call('GET', '/api/auth/.well-known/jwks.json')[1]
    assert len(jwks['keys']) == 1
    assert not {'d', 'p', 'q', 'dp', 'dq', 'qi'}.intersection(jwks['keys'][0])
    admin_id = str(uuid.UUID(identity['id']))
    admin_hash = sql(f"SELECT password_hash FROM auth_users WHERE id = '{admin_id}'")
    subprocess.run(['docker', 'compose', '--profile', 'auth', 'up', '-d', '--no-deps',
                    '--force-recreate', '--wait', '--wait-timeout', '180', 'auth-service'], cwd=ROOT, check=True)
    assert call('GET', '/api/auth/.well-known/jwks.json')[1] == jwks
    assert sql(f"SELECT password_hash FROM auth_users WHERE id = '{admin_id}'") == admin_hash
    call('GET', '/api/auth/me', token=stable['accessToken'])
    surviving = call('POST', '/api/auth/refresh', {'refreshToken': stable['refreshToken']})[1]
    call('POST', '/api/auth/logout', {'refreshToken': surviving['refreshToken']}, expected=204)
    call('POST', '/api/auth/logout', {'refreshToken': surviving['refreshToken']}, expected=204)
    call('POST', '/api/auth/refresh', {'refreshToken': surviving['refreshToken']}, expected=401)
    # Logout revokes refresh, while the short-lived access token keeps its documented lifetime.
    call('GET', '/api/auth/me', token=surviving['accessToken'])
    print('OK: key, accounts and sessions survive recreation; logout is idempotent and prevents renewal.')
finally:
    for user_id in created_users:
        sql(f"DELETE FROM auth_refresh_families WHERE user_id = '{user_id}'; DELETE FROM auth_users WHERE id = '{user_id}'")
    if created_users:
        print('Temporary API test accounts and sessions removed.')

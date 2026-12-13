"""Shared local API client; no credentials or tokens are printed."""
from pathlib import Path
import json
import os
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]

def settings():
    result = {}
    for line in (ROOT / '.env').read_text(encoding='utf-8-sig').splitlines():
        if line.strip() and not line.lstrip().startswith('#') and '=' in line:
            key, value = line.split('=', 1)
            result[key.strip()] = value.strip().strip('\'"')
    result.update(os.environ)
    return result

class ApiError(RuntimeError):
    def __init__(self, status, path, body):
        self.status, self.path, self.body = status, path, body
        super().__init__(f'HTTP {status} at {path}: {body.get("code", "request_failed")}')

class Client:
    def __init__(self):
        self.config = settings()
        self.auth = 'http://127.0.0.1:' + self.config.get('AUTH_PORT', '8081')
        self.orchard = 'http://127.0.0.1:' + self.config.get('ORCHARD_PORT', '8082')
        self.token = None

    def request(self, method, path, body=None, *, token=None, auth=False, expected=200):
        headers = {'Content-Type': 'application/json'}
        credential = token if token is not None else self.token
        if credential:
            headers['Authorization'] = 'Bearer ' + credential
        request = urllib.request.Request((self.auth if auth else self.orchard) + path,
            data=json.dumps(body, allow_nan=False).encode() if body is not None else None,
            headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=120) as response:
                status, raw = response.status, response.read()
        except urllib.error.HTTPError as error:
            status, raw = error.code, error.read()
        decoded = json.loads(raw) if raw else None
        if status != expected:
            raise ApiError(status, path, decoded or {})
        return decoded

    def login_admin(self):
        session = self.request('POST', '/api/auth/login', {
            'email': self.config.get('AUTH_BOOTSTRAP_ADMIN_EMAIL', 'admin@olivesmart.local'),
            'password': self.config['AUTH_BOOTSTRAP_ADMIN_PASSWORD']}, auth=True)
        self.token = session['accessToken']
        return session

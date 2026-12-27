"""Provision only OliveSmart Sonar projects and Jenkins Secret text credentials.

Reads administrator access from ignored local files; never logs response bodies,
passwords or tokens. Existing unrelated projects and credentials are not changed.
Run without --apply first to inspect the authenticated plan.
"""
import argparse
import base64
from datetime import date, timedelta
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import subprocess
import urllib.error
import urllib.parse
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / '.runtime/sonar'
MODULES = ('frontend', 'inference-service', 'api-gateway', 'auth-service',
           'orchard-service', 'analysis-service')


def env_file(path):
    return dict(line.split('=', 1) for line in path.read_text(encoding='utf-8-sig').splitlines()
                if '=' in line and not line.lstrip().startswith('#'))


def protected_write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.touch(mode=0o600)
    if os.name == 'nt':
        identity = subprocess.check_output(['whoami'], text=True).strip()
        result = subprocess.run(['icacls', str(path), '/inheritance:r', '/grant:r',
                                 identity + ':F', 'SYSTEM:F'], capture_output=True)
        if result.returncode:
            raise RuntimeError('Cannot protect local secret file')
    else:
        path.chmod(0o600)
    path.write_text(value, encoding='utf-8')


class Api:
    def __init__(self, base, authorization):
        # Refuse forwarding administrator credentials to an arbitrary endpoint.
        if base.rstrip('/') not in ('http://127.0.0.1:9999', 'http://127.0.0.1:9090'):
            raise RuntimeError('Only the verified local Sonar/Jenkins endpoints are allowed')
        self.base = base.rstrip('/')
        self.authorization = authorization
        self.opener = urllib.request.build_opener(
            urllib.request.HTTPCookieProcessor(CookieJar()), NoRedirect())

    def call(self, path, values=None, headers=None):
        data = urllib.parse.urlencode(values).encode() if values is not None else None
        request = urllib.request.Request(self.base + path, data=data, headers={
            'Authorization': self.authorization, **(headers or {})})
        try:
            with self.opener.open(request, timeout=30) as response:
                body = response.read()
                return json.loads(body) if body else {}
        except urllib.error.HTTPError as error:
            if error.code in (302, 303) and values is not None:
                return {}
            raise RuntimeError(f'API refused {path.split("?")[0]} (HTTP {error.code}); response hidden') from None
        except (urllib.error.URLError, json.JSONDecodeError):
            raise RuntimeError('API unavailable or unexpected response; details hidden') from None


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def basic(username, password):
    return 'Basic ' + base64.b64encode((username + ':' + password).encode()).decode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    settings = env_file(PRIVATE / 'admin.env')
    token = settings.get('SONAR_ADMIN_TOKEN', '')
    username, password = settings.get('SONAR_USERNAME', ''), settings.get('SONAR_PASSWORD', '')
    if not token and not (username and password):
        raise RuntimeError('Administrator access missing: complete .runtime/sonar/admin.env locally')
    sonar = Api(settings.get('SONAR_URL', 'http://127.0.0.1:9999'),
                basic(token, '') if token else basic(username, password))
    if not sonar.call('/api/authentication/validate').get('valid'):
        raise RuntimeError('Sonar administrator authentication failed')
    # An authenticated user must actually possess system-administration permission.
    sonar.call('/api/permissions/users?permission=admin&ps=1')
    jsettings = env_file(ROOT / '.runtime/jenkins-account/jenkins-account.env')
    jenkins = Api(jsettings['JENKINS_URL'], basic(jsettings['JENKINS_USERNAME'], jsettings['JENKINS_PASSWORD']))
    store = '/credentials/store/system/domain/_/'
    credentials = jenkins.call(store + 'api/json?tree=credentials[id,typeName]')['credentials']
    before = {c['id']: c for c in credentials}
    crumb = jenkins.call('/crumbIssuer/api/json')
    csrf = {crumb['crumbRequestField']: crumb['crumb']}
    report_path = PRIVATE / 'configuration-report.json'
    report = json.loads(report_path.read_text()) if report_path.exists() else {'projects': {}}

    def save():
        report_path.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')

    plan = []
    for module in MODULES:
        key, cid = 'olivesmart-' + module, 'olivesmart-sonar-' + module
        query = urllib.parse.urlencode({'projects': key, 'ps': 1})
        found = sonar.call('/api/projects/search?' + query).get('components', [])
        own = report['projects'].get(key, {})
        if found and not own.get('managedByThisPreparation'):
            raise RuntimeError(f'Existing project {key} has no local ownership record; left unchanged')
        if cid in before and not own.get('credentialRegistered'):
            raise RuntimeError(f'Existing credential {cid} has no ownership record; left unchanged')
        plan.append((module, key, cid, bool(found)))
    print('Authenticated plan: six OliveSmart projects, six project-scoped analysis tokens.')
    print('Existing credentials inspected: ' + str(len(before)))
    if not args.apply:
        print('No changes made. Use --apply to provision the verified plan.')
        return

    expires = (date.today() + timedelta(days=90)).isoformat()
    for module, key, cid, exists in plan:
        own = report['projects'].setdefault(key, {'managedByThisPreparation': True})
        save()
        if not exists:
            sonar.call('/api/projects/create', {'project': key, 'name': 'OliveSmart - ' + module,
                                                'visibility': 'private'})
        own['projectPresent'] = True
        save()
        if cid in before:
            if before[cid].get('typeName') != 'Secret text':
                raise RuntimeError('Unexpected existing OliveSmart credential type')
            print('Already configured: ' + key)
            continue
        recovery = PRIVATE / (module + '-token.json')
        if recovery.exists():
            secret = json.loads(recovery.read_text())
            if secret.get('projectKey') != key:
                raise RuntimeError('Private token project mismatch')
        else:
            name = 'olivesmart-jenkins-' + module + '-' + uuid.uuid4().hex[:12]
            generated = sonar.call('/api/user_tokens/generate', {
                'name': name, 'type': 'PROJECT_ANALYSIS_TOKEN',
                'projectKey': key, 'expirationDate': expires})
            secret = {'projectKey': key, 'name': name, 'expirationDate': expires,
                      'token': generated['token']}
            protected_write(recovery, json.dumps(secret))
        check = Api(sonar.base, basic(secret['token'], ''))
        if not check.call('/api/authentication/validate').get('valid'):
            raise RuntimeError('Generated analysis token validation failed')
        form = {'': '0', 'credentials': {
            'scope': 'GLOBAL', 'id': cid,
            'description': 'SonarQube project analysis only: ' + key,
            'secret': secret['token'],
            '$class': 'org.jenkinsci.plugins.plaincredentials.impl.StringCredentialsImpl',
            'stapler-class': 'org.jenkinsci.plugins.plaincredentials.impl.StringCredentialsImpl'}}
        jenkins.call(store + 'createCredentials', {'json': json.dumps(form)}, csrf)
        current = jenkins.call(store + 'api/json?tree=credentials[id,typeName]')['credentials']
        actual = {c['id']: c for c in current}
        if any(actual.get(k) != v for k, v in before.items()):
            raise RuntimeError('Existing credential metadata changed; stop for investigation')
        if actual.get(cid, {}).get('typeName') != 'Secret text':
            raise RuntimeError('New Jenkins credential was not confirmed')
        own.update(credentialId=cid, credentialRegistered=True,
                   tokenName=secret['name'], expirationDate=secret['expirationDate'],
                   tokenType='PROJECT_ANALYSIS_TOKEN', authenticationValidated=True)
        save()
        print('Configured and verified: ' + key + ' -> ' + cid)
    metadata = sonar.call('/api/user_tokens/search').get('userTokens', [])
    gates = {}
    for module in MODULES:
        key = 'olivesmart-' + module
        own = report['projects'][key]
        matches = [item for item in metadata if item['name'] == own['tokenName']]
        if (len(matches) != 1 or matches[0].get('type') != 'PROJECT_ANALYSIS_TOKEN'
                or matches[0].get('project', {}).get('key') != key
                or matches[0].get('isExpired', True)):
            raise RuntimeError('Project token scope or expiration verification failed: ' + key)
        project = sonar.call('/api/projects/search?' + urllib.parse.urlencode({'projects': key}))
        components = project.get('components', [])
        if len(components) != 1 or components[0].get('visibility') != 'private':
            raise RuntimeError('Private project verification failed: ' + key)
        gate = sonar.call('/api/qualitygates/get_by_project?' + urllib.parse.urlencode({'project': key}))
        gates[key] = gate.get('qualityGate', {}).get('name')
    report.update(existingCredentialMetadataPreserved=True, analysesExecuted=False,
                  serverProjectAndTokenMetadataValidated=True, qualityGates=gates,
                  globalQualityGateUnchanged=True, globalJenkinsSonarSettingsUnchanged=True)
    save()
    print('PASS: six project-scoped credentials prepared; no source analysis or deployment run.')


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        if isinstance(error, RuntimeError):
            print('STOP: ' + str(error))
        else:
            print('STOP: configuration could not complete (' + type(error).__name__ + '); details hidden')
        raise SystemExit(1) from None

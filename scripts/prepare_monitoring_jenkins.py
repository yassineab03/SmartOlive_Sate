"""Prepare only OliveSmart monitoring secrets and its new Jenkins Secret file.

Existing Grafana/collector passwords, data volumes, jobs and credentials are preserved.
Run with --apply to create the private immutable volume and register the own credential.
"""
import argparse
import base64
import hashlib
import io
import json
from pathlib import Path
import re
import subprocess
import tarfile
import urllib.parse
import urllib.request

from configure_olivesmart_sonar import Api, basic, env_file, protected_write

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / '.runtime/monitoring'
OUTPUT = ROOT / '.runtime/monitoring-jenkins'
CID = 'olivesmart-monitoring-env'


def docker(*args, data=None):
    result = subprocess.run(['docker', *args], input=data, capture_output=True)
    if result.returncode:
        raise RuntimeError('Monitoring Docker operation failed; details hidden')
    return result.stdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    secrets = {'metrics_password': (PRIVATE / 'metrics-password.txt').read_bytes().strip(),
               'grafana_password': (PRIVATE / 'grafana-password.txt').read_bytes().strip()}
    if any(not re.fullmatch(b'[a-f0-9]{64}', value) for value in secrets.values()):
        raise RuntimeError('Existing monitoring secrets are missing or invalid; no password was changed')
    for name in ('olivesmart-monitoring_prometheus_data', 'olivesmart-monitoring_grafana_data'):
        detail = json.loads(docker('volume', 'inspect', name))[0]
        if (detail.get('Labels') or {}).get('com.docker.compose.project') != 'olivesmart-monitoring':
            raise RuntimeError('Existing monitoring data volume ownership mismatch')
    settings = env_file(ROOT / '.runtime/jenkins-account/jenkins-account.env')
    jenkins = Api(settings['JENKINS_URL'], basic(settings['JENKINS_USERNAME'], settings['JENKINS_PASSWORD']))
    store = '/credentials/store/system/domain/_/'
    before = {c['id']: c for c in jenkins.call(store + 'api/json?tree=credentials[id,typeName]')['credentials']}
    report_path = OUTPUT / 'prepared.json'
    own = json.loads(report_path.read_text()) if report_path.exists() else {}
    if CID in before and not own.get('credentialRegistered'):
        raise RuntimeError('Existing credential has no own preparation record; it was preserved')
    hashes = {n: hashlib.sha256(v).hexdigest() for n, v in sorted(secrets.items())}
    digest = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    volume = 'olivesmart_monitoring_secrets_' + digest[:16]
    print('Plan: reuse both monitoring data volumes and passwords; prepare one own secret volume/credential.')
    if not args.apply:
        return
    OUTPUT.mkdir(parents=True, exist_ok=True)
    exists = subprocess.run(['docker', 'volume', 'inspect', volume], capture_output=True)
    if exists.returncode:
        docker('volume', 'create', '--label', 'com.olivesmart.role=monitoring-secrets', volume)
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode='w') as archive:
            for name, value in secrets.items():
                info = tarfile.TarInfo(name)
                info.size, info.mode = len(value), 0o600
                archive.addfile(info, io.BytesIO(value))
        code = ('import sys,tarfile,os; '
                'tarfile.open(fileobj=sys.stdin.buffer,mode="r|*").extractall("/bundle",filter="data"); '
                'os.chown("/bundle/metrics_password",65534,65534); '
                'os.chown("/bundle/grafana_password",472,0)')
        docker('run', '--rm', '--pull=never', '--network', 'none', '--user', '0', '-i',
               '--mount', 'type=volume,source=' + volume + ',target=/bundle',
               '--entrypoint', 'python', 'olivesmart-ci-python:1', '-c', code, data=stream.getvalue())
    detail = json.loads(docker('volume', 'inspect', volume))[0]
    if (detail.get('Labels') or {}).get('com.olivesmart.role') != 'monitoring-secrets':
        raise RuntimeError('Private volume ownership mismatch')
    code = ('import hashlib,json,sys; from pathlib import Path; '
            'p=Path("/bundle"); '
            'h={n:hashlib.sha256((p/n).read_bytes()).hexdigest() for n in ["grafana_password","metrics_password"]}; '
            'assert hashlib.sha256(json.dumps(h,sort_keys=True).encode()).hexdigest()==sys.argv[1]')
    docker('run', '--rm', '--pull=never', '--network', 'none', '--read-only', '--user', '0',
           '--mount', 'type=volume,source=' + volume + ',target=/bundle,readonly',
           '--entrypoint', 'python', 'olivesmart-ci-python:1', '-c', code, digest)
    content = ('OLIVESMART_METRICS_PASSWORD=' + secrets['metrics_password'].decode() + '\n'
               'OLIVESMART_GRAFANA_PASSWORD=' + secrets['grafana_password'].decode() + '\n'
               'OLIVESMART_MONITORING_SECRETS_VOLUME=' + volume + '\n')
    protected_write(OUTPUT / 'monitoring.env', content)
    if CID not in before:
        crumb = jenkins.call('/crumbIssuer/api/json')
        csrf = {crumb['crumbRequestField']: crumb['crumb']}
        form = {'': '0', 'credentials': {
            'scope': 'GLOBAL', 'id': CID, 'description': 'OliveSmart monitoring deployment only; existing local secrets',
            'fileName': 'olivesmart-monitoring.env', 'secretBytes': base64.b64encode(content.encode()).decode(),
            '$class': 'org.jenkinsci.plugins.plaincredentials.impl.FileCredentialsImpl',
            'stapler-class': 'org.jenkinsci.plugins.plaincredentials.impl.FileCredentialsImpl'}}
        jenkins.call(store + 'createCredentials', {'json': json.dumps(form)}, csrf)
    after = {c['id']: c for c in jenkins.call(store + 'api/json?tree=credentials[id,typeName]')['credentials']}
    if any(after.get(k) != v for k, v in before.items()) or after.get(CID, {}).get('typeName') != 'Secret file':
        raise RuntimeError('Credential metadata verification failed')
    # Read only this new credential in Jenkins and compare a digest, never its value.
    crumb = jenkins.call('/crumbIssuer/api/json')
    script = '''
import com.cloudbees.plugins.credentials.CredentialsProvider
import com.cloudbees.plugins.credentials.domains.Domain
import jenkins.model.Jenkins
def own = CredentialsProvider.lookupStores(Jenkins.get()).collectMany { it.getCredentials(Domain.global()) }.find { it.id == "olivesmart-monitoring-env" }
assert own instanceof org.jenkinsci.plugins.plaincredentials.FileCredentials
def stream = own.content
try { println java.security.MessageDigest.getInstance("SHA-256").digest(stream.bytes).encodeHex().toString() }
finally { stream.close() }
'''
    request = urllib.request.Request(jenkins.base + '/scriptText',
        data=urllib.parse.urlencode({'script': script}).encode(),
        headers={'Authorization': jenkins.authorization, crumb['crumbRequestField']: crumb['crumb']})
    with jenkins.opener.open(request, timeout=30) as response:
        fingerprint = response.read().decode().strip()
    expected = hashlib.sha256(content.encode()).hexdigest()
    if fingerprint != expected:
        raise RuntimeError('Own Jenkins credential content mismatch; it was not overwritten')
    report = {'credentialId': CID, 'credentialRegistered': True, 'secretVolume': volume,
              'envSha256': expected, 'credentialContentVerified': True,
              'existingCredentialMetadataPreserved': True, 'passwordsPreserved': True,
              'dataVolumesPreserved': True, 'deployed': False}
    report_path.write_text(json.dumps(report, indent=2))
    print('PASS: own Jenkins Secret file prepared; passwords and existing credentials preserved. No deployment run.')


if __name__ == '__main__':
    try:
        main()
    except Exception:
        print('STOP: monitoring preparation failed; sensitive details hidden.')
        raise SystemExit(1) from None

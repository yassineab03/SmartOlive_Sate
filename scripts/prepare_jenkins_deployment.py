"""Prepare private deployment parameters and versioned GRU/script volumes.

Does not deploy applications, change database passwords or configure Jenkins auth.
Existing OliveSmart database/key volumes must exist. Secrets are never printed.
"""
from pathlib import Path
import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
HELPER = 'olivesmart-ci-python:1'
APP_NAMES = ['frontend', 'api-gateway', 'auth-service', 'orchard-service', 'analysis-service', 'inference-service']


def docker(*args, data=None, check=True):
    result = subprocess.run(['docker', *args], input=data, capture_output=True)
    if check and result.returncode:
        # Docker/Compose errors can contain expanded environment values.
        raise RuntimeError('Docker operation failed: ' + ' '.join(args[:2]))
    return result


def env_values(path):
    values = {}
    for raw in path.read_text(encoding='utf-8-sig').splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if '=' not in line:
            raise ValueError('Invalid local environment file')
        key, value = line.split('=', 1)
        if not re.fullmatch(r'[A-Z][A-Z0-9_]*', key):
            raise ValueError('Invalid environment variable name')
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        values[key] = value
    return values


def package_digest(files):
    hashes = {name: hashlib.sha256(data).hexdigest() for name, data in sorted(files.items())}
    digest = hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
    return hashes, digest


def prepare_volume(role, files, metadata):
    hashes, digest = package_digest(files)
    name = 'olivesmart_' + role.replace('-', '_') + '_' + digest[:16]
    result = docker('volume', 'inspect', name, check=False)
    if result.returncode == 0:
        labels = json.loads(result.stdout)[0].get('Labels') or {}
        if labels.get('com.olivesmart.content-sha256') != digest or labels.get('com.olivesmart.role') != role:
            raise RuntimeError('Existing volume has unexpected ownership or provenance: ' + name)
    else:
        docker('volume', 'create', '--label', 'com.olivesmart.role=' + role,
               '--label', 'com.olivesmart.content-sha256=' + digest, name)
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode='w') as archive:
            for filename, data in files.items():
                entry = tarfile.TarInfo(filename)
                entry.mode = 0o444
                entry.size = len(data)
                archive.addfile(entry, io.BytesIO(data))
        unpack = "import sys,tarfile; tarfile.open(fileobj=sys.stdin.buffer,mode='r|').extractall('/payload',filter='data')"
        docker('run', '--rm', '--pull=never', '--network', 'none', '--user', '0:0',
               '--mount', 'type=volume,source=' + name + ',target=/payload',
               '-i', HELPER, 'python', '-c', unpack, data=buffer.getvalue())
    verify = ("import json,hashlib;from pathlib import Path;expected=json.loads(" + repr(json.dumps(hashes)) + ");"
              "assert all(hashlib.sha256((Path('/payload')/n).read_bytes()).hexdigest()==h for n,h in expected.items());"
              "print('Volume content verified')")
    docker('run', '--rm', '--pull=never', '--network', 'none', '--read-only', '--user', '1000:1000',
           '--mount', 'type=volume,source=' + name + ',target=/payload,readonly',
           HELPER, 'python', '-c', verify)
    return {'name': name, 'sha256': digest, 'files': hashes, **metadata}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-env', default='.env')
    parser.add_argument('--model-dir', default='ai/inference-service/artifacts')
    args = parser.parse_args()
    output = ROOT / '.runtime/deploy'
    output.mkdir(parents=True, exist_ok=True)
    source = env_values(ROOT / args.source_env)
    required = ['POSTGRES_PASSWORD', 'AUTH_DB_PASSWORD', 'ORCHARD_DB_PASSWORD', 'ANALYSIS_DB_PASSWORD',
                'AUTH_BOOTSTRAP_ADMIN_PASSWORD']
    if any(not source.get(key) or source[key].startswith('replace_') for key in required):
        raise ValueError('The five local deployment passwords must already be configured')
    for volume in ['olivesmart_postgres_data', 'olivesmart_auth_keys']:
        labels = json.loads(docker('volume', 'inspect', volume).stdout)[0].get('Labels') or {}
        if labels.get('com.docker.compose.project') != 'olivesmart':
            raise RuntimeError('Expected an existing OliveSmart volume: ' + volume)

    model_dir = ROOT / args.model_dir
    manifest = json.loads((model_dir / 'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('family') != 'GRU' or manifest.get('window') != 6:
        raise ValueError('Expected the six-month GRU artifact package')
    if set(manifest.get('files_sha256', {})) != {'weights.pt', 'normalization.json'}:
        raise ValueError('Unexpected model file list')
    model_files = {name: (model_dir / name).read_bytes() for name in ['manifest.json', 'weights.pt', 'normalization.json']}
    for name, expected in manifest['files_sha256'].items():
        if hashlib.sha256(model_files[name]).hexdigest() != expected:
            raise ValueError('Artifact checksum mismatch: ' + name)
    if (model_dir / 'parity_report.json').exists():
        model_files['parity_report.json'] = (model_dir / 'parity_report.json').read_bytes()
    model = prepare_volume('gru-model', model_files, {'modelVersion': manifest['model_version']})
    script_files = {}
    for name in ['20-create-service-databases.sh', 'healthcheck.sh', 'check-access.sh']:
        destination = ('init/' if name.startswith('20-') else 'scripts/') + name
        script_files[destination] = (ROOT / 'infra/postgres' / name).read_text(encoding='utf-8-sig').replace('\r\n', '\n').encode()
    scripts = prepare_volume('postgres-scripts', script_files, {})

    values = env_values(ROOT / 'deploy/.env.example')
    for key in list(values):
        if key in source:
            values[key] = source[key]
    revision = subprocess.run(['git', 'rev-parse', 'HEAD'], capture_output=True, text=True, check=True).stdout.strip()
    values.update(OLIVESMART_COMPOSE_PROJECT='olivesmart', OLIVESMART_IMAGE_PREFIX='olivesmart',
                  OLIVESMART_IMAGE_TAG=revision, OLIVESMART_POSTGRES_VOLUME='olivesmart_postgres_data',
                  OLIVESMART_AUTH_KEYS_VOLUME='olivesmart_auth_keys', OLIVESMART_MODEL_VOLUME=model['name'],
                  OLIVESMART_POSTGRES_SCRIPTS_VOLUME=scripts['name'])
    secret_file = output / 'olivesmart.env'
    def literal(value):
        if any(character in value for character in ['\n', '\r', '\x00']):
            raise ValueError('Multiline environment values are unsupported')
        return "'" + value.replace("'", "\\'") + "'"
    secret_file.write_text(''.join(key + '=' + literal(value) + '\n' for key, value in values.items()), encoding='utf-8')
    if os.name == 'nt':
        identity = subprocess.run(['whoami'], capture_output=True, text=True, check=True).stdout.strip()
        subprocess.run(['icacls', str(secret_file), '/inheritance:r', '/grant:r', identity + ':(F)', 'SYSTEM:(F)'],
                       capture_output=True, check=True)
    else:
        secret_file.chmod(0o600)

    command = ['compose', '--env-file', str(secret_file), '--project-name', 'olivesmart', '-f', 'compose.yaml',
               '-f', 'compose.full.yaml', '-f', 'compose.deploy.yaml', '--profile', 'full', 'config', '--format', 'json']
    config = json.loads(docker(*command).stdout)
    if config['name'] != 'olivesmart':
        raise RuntimeError('Unexpected Compose project')
    for service in config['services'].values():
        if any(mount.get('type') == 'bind' for mount in service.get('volumes', [])):
            raise RuntimeError('A workspace bind mount remains in deployment configuration')
    for name in APP_NAMES:
        if config['services'][name].get('build'):
            raise RuntimeError('Deployment must use prebuilt images')
    for key in ['POSTGRES_PASSWORD', 'AUTH_DB_PASSWORD', 'ORCHARD_DB_PASSWORD', 'ANALYSIS_DB_PASSWORD']:
        if config['services']['postgres']['environment'][key] != source[key]:
            raise RuntimeError('Environment value did not survive Compose parsing')
    report = {'project': 'olivesmart', 'credentialId': 'olivesmart-env', 'credentialKind': 'Secret file',
              'model': model, 'postgresScripts': scripts, 'plannedImageTag': revision,
              'existingVolumesPreserved': ['olivesmart_postgres_data', 'olivesmart_auth_keys'],
              'composeValidated': True, 'bindMounts': 0, 'jenkinsCredentialRegistered': False,
              'applicationDeployed': False}
    (output / 'deployment-manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print('PASS: deployment parameters prepared; existing database passwords and volumes preserved.')
    print('Private credential file: .runtime/deploy/olivesmart.env (contents not printed)')
    print('GRU volume:', model['name'])
    print('Scripts volume:', scripts['name'])
    print('No application was deployed and no Jenkins credential was created.')


if __name__ == '__main__':
    main()

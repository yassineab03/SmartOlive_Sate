"""Validate the monitoring preparation from a private temporary Jenkins workspace.

No build, application deployment or Jenkins job configuration is changed.
The prepared public config volume is kept for future deployments.
"""
import io
import json
from pathlib import Path
import subprocess
import tarfile
import uuid

ROOT = Path(__file__).resolve().parents[1]
CLI = '/var/jenkins_home/tools/tp30-27.5.1/bin/docker'


def run(*args, data=None):
    result = subprocess.run(['docker', *args], input=data, capture_output=True)
    if result.returncode:
        raise RuntimeError('Jenkins monitoring validation failed; output hidden')
    return result.stdout


def main():
    prefix = '/var/jenkins_home/workspace/olivesmart-monitoring-check-'
    suffix = uuid.uuid4().hex
    workspace = prefix + suffix
    private = workspace + '@tmp'
    try:
        run('exec', 'jenkins', 'mkdir', '-m', '700', workspace, private)
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode='w') as archive:
            paths = ['compose.yaml', 'compose.full.yaml', 'compose.deploy.yaml', 'compose.metrics.deploy.yaml',
                     'compose.monitoring.yaml', 'compose.monitoring.deploy.yaml', 'deploy/validate.sh',
                     'infra/jenkins/run-tool.sh', 'deploy/monitoring', 'infra/monitoring/prometheus',
                     'infra/monitoring/grafana']
            for name in paths:
                archive.add(ROOT / name, arcname=name)
        run('exec', '-i', 'jenkins', 'tar', '--no-same-owner', '-xf', '-', '-C', workspace, data=stream.getvalue())
        stream = io.BytesIO()
        with tarfile.open(fileobj=stream, mode='w') as archive:
            for name, source in [('monitoring.env', ROOT / '.runtime/monitoring-jenkins/monitoring.env'),
                                 ('application.env', ROOT / '.runtime/deploy/olivesmart.env')]:
                data = source.read_bytes()
                entry = tarfile.TarInfo(name)
                entry.size, entry.mode = len(data), 0o600
                archive.addfile(entry, io.BytesIO(data))
        run('exec', '-i', 'jenkins', 'tar', '--no-same-owner', '-xf', '-', '-C', private, data=stream.getvalue())
        env = ['-e', 'WORKSPACE=' + workspace, '-e', 'MONITORING_ENV_FILE=' + private + '/monitoring.env',
               '-e', 'ENV_FILE=' + private + '/application.env', '-e', 'OLIVESMART_DOCKER_CLI=' + CLI]
        run('exec', *env, '-w', workspace, 'jenkins', 'sh', 'deploy/monitoring/prepare.sh')
        run('exec', *env, '-w', workspace, 'jenkins', 'sh', 'deploy/validate.sh')
        run('exec', '-i', 'jenkins', CLI, 'run', '--rm', '--pull=never',
            '--network', 'olivesmart-monitoring_default', '--env-file', private + '/monitoring.env',
            '-i', '--entrypoint', 'python', 'olivesmart-ci-python:1', '-',
            data=(ROOT / 'deploy/monitoring/verify.py').read_bytes())
        public = run('exec', 'jenkins', 'cat', workspace + '/.runtime/monitoring-deploy/config.env').decode()
        values = dict(line.split('=', 1) for line in public.splitlines() if '=' in line)
        folder = ROOT / '.runtime/monitoring-jenkins'
        (folder / 'config.env').write_text(public)
        (folder / 'validated.json').write_text(json.dumps({'preparedFromJenkins': True,
            'applicationComposeValidated': True, 'monitoringComposeValidated': True,
            'liveMonitoringVerified': True,
            'configVolume': values['OLIVESMART_MONITORING_CONFIG_VOLUME'],
            'configSha256': values['OLIVESMART_MONITORING_CONFIG_SHA'], 'deployed': False}, indent=2))
        print('PASS: real Jenkins/Docker preparation and both Compose configurations validated; no service changed.')
    finally:
        if not workspace.startswith(prefix) or len(workspace.removeprefix(prefix)) != 32:
            raise RuntimeError('Refusing to clean an unexpected workspace')
        run('exec', 'jenkins', 'rm', '-rf', '--', workspace, private)


if __name__ == '__main__':
    try:
        main()
    except Exception:
        print('STOP: Jenkins monitoring validation failed; sensitive output hidden.')
        raise SystemExit(1) from None

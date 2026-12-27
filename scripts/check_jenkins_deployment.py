"""Check deployment parameters from Jenkins without deploying the application.

The private env file is copied into a temporary, permission-restricted directory
outside the check workspace and removed in finally. No Jenkins credential is read.
"""
from pathlib import Path
import io
import json
import subprocess
import tarfile
import uuid

ROOT = Path(__file__).resolve().parents[1]
CLI = '/var/jenkins_home/tools/tp30-27.5.1/bin/docker'


def run(*args, data=None):
    result = subprocess.run(['docker', *args], input=data, capture_output=True)
    if result.returncode:
        raise RuntimeError('Deployment verification failed: ' + ' '.join(args[:2]))
    return result.stdout.decode()


def main():
    directory = ROOT / '.runtime/deploy'
    report = json.loads((directory / 'deployment-manifest.json').read_text(encoding='utf-8'))
    suffix = uuid.uuid4().hex
    workspace = '/var/jenkins_home/workspace/olivesmart-deploy-check-' + suffix
    temporary = workspace + '@tmp'
    try:
        run('exec', 'jenkins', 'mkdir', '-m', '700', workspace, temporary)
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode='w') as archive:
            for name in ['compose.yaml', 'compose.full.yaml', 'compose.deploy.yaml',
                         'compose.metrics.deploy.yaml', 'deploy/validate.sh']:
                archive.add(ROOT / name, arcname=name)
        run('exec', '-i', 'jenkins', 'tar', '--no-same-owner', '-xf', '-', '-C', workspace,
            data=buffer.getvalue())
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode='w') as archive:
            for name, source in [('olivesmart.env', directory / 'olivesmart.env'),
                                 ('monitoring.env', ROOT / '.runtime/monitoring-jenkins/monitoring.env')]:
                private = source.read_bytes()
                entry = tarfile.TarInfo(name)
                entry.mode = 0o600
                entry.size = len(private)
                archive.addfile(entry, io.BytesIO(private))
        run('exec', '-i', 'jenkins', 'tar', '--no-same-owner', '-xf', '-', '-C', temporary,
            data=buffer.getvalue())
        del private
        run('exec', '-e', 'ENV_FILE=' + temporary + '/olivesmart.env',
            '-e', 'MONITORING_ENV_FILE=' + temporary + '/monitoring.env', '-w', workspace,
            'jenkins', 'sh', 'deploy/validate.sh')
        print('PASS: private Compose configuration validated from Jenkins; no service changed.', flush=True)

        scripts = report['postgresScripts']['name']
        run('exec', 'jenkins', CLI, 'run', '--rm', '--pull=never', '--network', 'none',
            '--mount', 'type=volume,source=' + scripts + ',target=/opt/olivesmart,volume-subpath=scripts,readonly',
            '--mount', 'type=volume,source=' + scripts + ',target=/docker-entrypoint-initdb.d,volume-subpath=init,readonly',
            '--entrypoint', '/bin/bash', 'postgis/postgis:16-3.5', '-c',
            'for file in /opt/olivesmart/*.sh /docker-entrypoint-initdb.d/*.sh; do bash -n "$file" || exit; done')
        print('PASS: versioned PostgreSQL script mounts and syntax verified from Jenkins.', flush=True)

        model = report['model']['name']
        model_check = """import json,math,torch
from pathlib import Path
from app.runtime import Predictor
from app.schemas import PredictRequest
torch.set_num_threads(1)
p=Predictor(Path('/models'))
months=['2024-08','2024-09','2024-10','2024-11','2024-12','2025-01']
request=PredictRequest.model_validate({'observations':[{'month':month,'ndvi':0.4,'savi':0.3,'red':0.1,'nir':0.2,'accepted':True} for month in months]})
one=p.predict(request);two=p.predict(request)
assert one==two and math.isfinite(one['predicted_ndvi']) and one['target_month']=='2025-02'
try:
    Path('/models/.write-check').write_text('must fail')
except OSError:
    pass
else:
    raise RuntimeError('Model mount must be read-only')
print(json.dumps({'modelVersion':one['model_version'],'targetMonth':one['target_month'],'functionalSyntheticPrediction':one['predicted_ndvi'],'readOnly':True}))
"""
        output = run('exec', 'jenkins', CLI, 'run', '--rm', '--pull=never', '--network', 'none',
                     '--cpus', '1', '--memory', '1g', '--mount',
                     'type=volume,source=' + model + ',target=/models,readonly',
                     '--entrypoint', 'python', 'olivesmart-inference-service', '-c', model_check)
        validation = json.loads(output)
        if validation['modelVersion'] != report['model']['modelVersion']:
            raise RuntimeError('Unexpected deployed model version')
        print('PASS: real GRU package loaded from the read-only volume; synthetic prediction is deterministic.', flush=True)
        report.update(jenkinsAccessValidated=True, modelLoadValidated=True,
                      readOnlyModel=True, postgresScriptMountsValidated=True,
                      functionalModelCheck=validation)
        (directory / 'deployment-manifest.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    finally:
        prefix = '/var/jenkins_home/workspace/olivesmart-deploy-check-'
        if not workspace.startswith(prefix) or len(workspace.removeprefix(prefix)) != 32:
            raise RuntimeError('Refusing to remove an unexpected path')
        run('exec', 'jenkins', 'rm', '-rf', '--', workspace, temporary)


if __name__ == '__main__':
    main()

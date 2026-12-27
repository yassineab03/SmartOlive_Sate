"""Exercise OliveSmart's CI tool images from Jenkins without touching existing jobs.

Run on Windows from the repository root with Python and Docker available.
Only a uniquely named OliveSmart workspace is created, then removed.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import argparse
import io
import json
import subprocess
import tarfile
import uuid


ROOT = Path(__file__).resolve().parents[1]
DOCKER_CLI = '/var/jenkins_home/tools/tp30-27.5.1/bin/docker'
JENKINS_HOME = '/var/jenkins_home'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jenkins', default='jenkins')
    parser.add_argument('--report-dir', default='.runtime/jenkins-tools-validation')
    args = parser.parse_args()
    report_dir = (ROOT / args.report_dir).resolve()
    report_dir.mkdir(parents=True, exist_ok=True)
    workspace = JENKINS_HOME + '/workspace/olivesmart-tools-check-' + uuid.uuid4().hex

    def docker(*command, **options):
        return subprocess.run(['docker', *command], check=True, **options)

    def command(tool, *arguments):
        process = subprocess.run([
            'docker', 'exec', '-e', 'WORKSPACE=' + workspace,
            '-w', workspace, args.jenkins,
            'sh', 'infra/jenkins/run-tool.sh', tool, *arguments,
        ], capture_output=True, text=True, timeout=300)
        output = process.stdout + process.stderr
        print(f'[{tool}] {arguments[0]}: exit {process.returncode}', flush=True)
        print(output.strip(), flush=True)
        if process.returncode:
            raise RuntimeError(f'{tool} command failed: {arguments[0]}')
        return output.strip()

    results = {}
    try:
        docker('exec', args.jenkins, 'mkdir', workspace)
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode='w') as archive:
            paths = [ROOT / 'infra/jenkins/run-tool.sh']
            for folder in ['app', 'tests']:
                paths.extend((ROOT / 'ai/inference-service' / folder).rglob('*.py'))
            for path in paths:
                archive.add(path, arcname=path.relative_to(ROOT).as_posix())
            browser = b"""const {chromium}=require('playwright');
(async()=>{const browser=await chromium.launch({headless:true});
const page=await browser.newPage();await page.setContent('<h1>OliveSmart CI</h1>');
if(await page.locator('h1').textContent()!=='OliveSmart CI')throw Error('Browser check failed');
console.log('Chromium '+browser.version()+' rendered the OliveSmart check');
await browser.close();})().catch(e=>{console.error(e.message);process.exit(1)});
"""
            entry = tarfile.TarInfo('check-browser.cjs')
            entry.size = len(browser)
            entry.mode = 0o644
            archive.addfile(entry, io.BytesIO(browser))
        docker('exec', '-i', args.jenkins, 'tar', '--no-same-owner', '-xf', '-', '-C', workspace,
               input=buffer.getvalue(), capture_output=True)
        docker('exec', args.jenkins, 'sh', '-n', workspace + '/infra/jenkins/run-tool.sh')
        for invalid in [JENKINS_HOME, JENKINS_HOME + '/workspace/',
                        JENKINS_HOME + '/workspace/../jobs']:
            rejected = subprocess.run([
                'docker', 'exec', '-e', 'WORKSPACE=' + invalid, '-w', workspace,
                args.jenkins, 'sh', 'infra/jenkins/run-tool.sh', 'frontend', 'node', '--version',
            ], capture_output=True, text=True, timeout=10)
            if rejected.returncode != 2:
                raise RuntimeError('Runner accepted an invalid workspace')
        results['workspaceGuards'] = 'PASS: home, parent workspace and traversal rejected'

        # The two independent checks run concurrently, with at most two tool containers.
        def frontend():
            versions = command('frontend', 'sh', '-c', 'node --version && npm --version && playwright --version')
            browser = command('frontend', 'node', 'check-browser.cjs')
            return {'versions': versions, 'browser': browser}

        def python():
            versions = command('python', 'python', '-c',
                'import sys,torch,pytest,httpx; assert sys.version_info[:2]==(3,12); '
                'assert torch.version.cuda is None; '
                'print(sys.version); print("PyTorch",torch.__version__); '
                'print("pytest",pytest.__version__); print("httpx",httpx.__version__)')
            tests = command('python', 'python', '-m', 'pytest',
                            'ai/inference-service/tests', '-q', '-p', 'no:cacheprovider',
                            '--junitxml=reports/inference-tests.xml')
            return {'versions': versions, 'tests': tests}

        with ThreadPoolExecutor(max_workers=2) as pool:
            front = pool.submit(frontend)
            py = pool.submit(python)
            results['frontend'] = front.result()
            results['python'] = py.result()

        results['sonar'] = command('sonar', 'sonar-scanner', '--version')
        # Verify the network route from a tool container, without any analysis token.
        results['sonarConnectivity'] = command('frontend', 'node', '-e',
            "fetch('http://host.docker.internal:9999/api/system/status')"
            ".then(async r=>{if(!r.ok)throw Error('HTTP '+r.status);const s=await r.json();"
            "if(s.status!=='UP')throw Error('SonarQube '+s.status);"
            "console.log('SonarQube '+s.version+' '+s.status)})"
            ".catch(e=>{console.error(e.message);process.exit(1)})")
        result = docker('exec', args.jenkins, 'cat', workspace + '/reports/inference-tests.xml',
                        capture_output=True)
        (report_dir / 'inference-tests.xml').write_bytes(result.stdout)
        results['passed'] = True
        (report_dir / 'tools-report.json').write_text(
            json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
        print('PASS: isolated tools work from Jenkins, including two parallel branches.', flush=True)
    finally:
        # workspace is a generated absolute path under this project's check prefix.
        prefix = JENKINS_HOME + '/workspace/olivesmart-tools-check-'
        if not workspace.startswith(prefix) or len(workspace.removeprefix(prefix)) != 32:
            raise RuntimeError('Refusing to clean an unexpected path')
        docker('exec', args.jenkins, 'rm', '-rf', '--', workspace)


if __name__ == '__main__':
    main()

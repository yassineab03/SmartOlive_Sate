"""Linux-only failure-injection tests: real shell scripts, fake scanner/Docker.

No Sonar token, Docker socket, database, Jenkins job or live deployment is used.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
MODULES = ('frontend', 'inference-service', 'api-gateway', 'auth-service',
           'orchard-service', 'analysis-service')
REVISION = 'a' * 40


@unittest.skipUnless(os.name == 'posix', 'Shell guards run on the Jenkins Linux node')
class PipelineGuards(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='olivesmart-guard-test-')
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        for relative in ('infra/sonar/scan.sh', 'deploy/assert-gates.sh',
                         'deploy/up.sh', 'deploy/validate.sh', 'deploy/monitoring/up.sh',
                         'infra/jenkins/build-images.sh'):
            destination = self.root / relative
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text((ROOT / relative).read_text(), encoding='utf-8')
        (self.root / 'infra/jenkins/run-tool.sh').write_text(
            '#!/bin/sh\nexit "${FAKE_SCANNER_EXIT:-0}"\n')
        binaries = self.root / 'bin'
        binaries.mkdir()
        git = binaries / 'git'
        git.write_text('#!/bin/sh\ncase "$*" in\n'
                       '  "rev-parse HEAD") echo "${FAKE_HEAD:-' + REVISION + '}" ;;\n'
                       '  "rev-parse refs/remotes/origin/dev") echo "${FAKE_DEV:-' + REVISION + '}" ;;\n'
                       '  *) exit 9 ;;\nesac\n')
        git.chmod(0o755)
        docker = binaries / 'docker-fake'
        docker.write_text('#!' + sys.executable + '\n'
                          'import json,os,sys\n'
                          'with open(os.environ["FAKE_DOCKER_LOG"],"a") as f: '
                          'f.write(json.dumps(sys.argv[1:])+"\\n")\n'
                          'if os.getenv("FAKE_IMAGE_MISSING") and sys.argv[1:3]==["image","inspect"]: sys.exit(1)\n'
                          'if os.getenv("FAKE_MONITORING_FAILED") and sys.argv[1:2]==["run"]: sys.exit(1)\n')
        docker.chmod(0o755)
        self.log = self.root / 'docker-calls.jsonl'
        self.environment = dict(os.environ, PATH=str(binaries) + os.pathsep + os.environ['PATH'],
                                OLIVESMART_IMAGE_TAG=REVISION, SONAR_TOKEN='synthetic-test-only',
                                OLIVESMART_DOCKER_CLI=str(docker),
                                FAKE_DOCKER_LOG=str(self.log), ENV_FILE=str(self.root / 'private.env'),
                                MONITORING_ENV_FILE=str(self.root / 'private.env'))
        (self.root / 'private.env').write_text('# Synthetic test: no secrets\n')
        monitoring = self.root / '.runtime/monitoring-deploy'
        monitoring.mkdir(parents=True)
        (monitoring / 'config.env').write_text('OLIVESMART_MONITORING_CONFIG_VOLUME=olivesmart_monitoring_config_' + 'a' * 16 + '\n')
        (self.root / 'deploy/monitoring/verify.py').write_text('# synthetic helper; not executed by fake Docker\n')

    def run_script(self, script, *args, **environment):
        return subprocess.run(['sh', script, *args], cwd=self.root,
                              env={**self.environment, **environment}, capture_output=True, text=True)

    def receipts(self):
        folder = self.root / 'reports/quality-gates'
        folder.mkdir(parents=True, exist_ok=True)
        for module in MODULES:
            (folder / (module + '.ok')).write_text(REVISION + '\n')
        return folder

    def docker_calls(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def test_scanner_failure_and_timeout_remove_previous_success(self):
        for code in ('1', '3'):
            with self.subTest(exit=code):
                folder = self.receipts()
                result = self.run_script('infra/sonar/scan.sh', 'frontend', FAKE_SCANNER_EXIT=code)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse((folder / 'frontend.ok').exists())
                self.assertNotEqual(self.run_script('deploy/up.sh').returncode, 0)
                self.assertEqual(self.docker_calls(), [])

    def test_scanner_success_records_exact_commit(self):
        result = self.run_script('infra/sonar/scan.sh', 'frontend')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / 'reports/quality-gates/frontend.ok').read_text(), REVISION + '\n')

    def test_each_missing_gate_blocks_deployment_and_image_build(self):
        for module in MODULES:
            with self.subTest(module=module):
                folder = self.receipts()
                (folder / (module + '.ok')).unlink()
                self.assertNotEqual(self.run_script('deploy/up.sh').returncode, 0)
                self.assertNotEqual(self.run_script('infra/jenkins/build-images.sh').returncode, 0)
                self.assertEqual(self.docker_calls(), [])

    def test_stale_gate_blocks_deployment(self):
        folder = self.receipts()
        (folder / 'auth-service.ok').write_text('b' * 40 + '\n')
        self.assertNotEqual(self.run_script('deploy/up.sh').returncode, 0)
        self.assertEqual(self.docker_calls(), [])

    def test_changed_checkout_and_non_dev_revision_block_deployment(self):
        self.receipts()
        for variable in ('FAKE_HEAD', 'FAKE_DEV'):
            with self.subTest(variable=variable):
                self.assertNotEqual(self.run_script('deploy/up.sh', **{variable: 'b' * 40}).returncode, 0)
                self.assertEqual(self.docker_calls(), [])

    def test_missing_image_blocks_compose_up(self):
        self.receipts()
        self.assertNotEqual(self.run_script('deploy/up.sh', FAKE_IMAGE_MISSING='1').returncode, 0)
        self.assertFalse(any('up' in call for call in self.docker_calls()))

    def test_success_uses_fixed_project_wait_and_no_build(self):
        self.receipts()
        result = self.run_script('deploy/up.sh')
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.docker_calls()
        up = [call for call in calls if 'up' in call]
        self.assertEqual(len(up), 1)
        self.assertIn('--wait', up[0])
        self.assertIn('--no-build', up[0])
        self.assertIn('compose.metrics.deploy.yaml', up[0])
        self.assertEqual(up[0].count('--env-file'), 2)
        self.assertEqual(up[0][up[0].index('--project-name') + 1], 'olivesmart')
        self.assertEqual(up[0][up[0].index('--pull') + 1], 'never')
        self.assertFalse(any(arg in ('down', 'prune', '--remove-orphans', '--volumes') for call in calls for arg in call))

    def test_missing_monitoring_credential_blocks_application_change(self):
        self.receipts()
        result = self.run_script('deploy/up.sh', MONITORING_ENV_FILE=str(self.root / 'missing.env'))
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.docker_calls(), [])

    def test_monitoring_requires_all_current_dev_gates(self):
        self.assertNotEqual(self.run_script('deploy/monitoring/up.sh').returncode, 0)
        self.assertEqual(self.docker_calls(), [])

    def test_monitoring_preserves_fixed_project_and_waits(self):
        self.receipts()
        result = self.run_script('deploy/monitoring/up.sh')
        self.assertEqual(result.returncode, 0, result.stderr)
        up = next(call for call in self.docker_calls() if 'up' in call)
        self.assertEqual(up[up.index('--project-name') + 1], 'olivesmart-monitoring')
        self.assertIn('compose.monitoring.deploy.yaml', up)
        self.assertIn('--no-build', up)
        self.assertIn('--wait', up)
        self.assertEqual(up[up.index('--pull') + 1], 'never')

    def test_monitoring_verification_failure_fails_stage(self):
        self.receipts()
        result = self.run_script('deploy/monitoring/up.sh', FAKE_MONITORING_FAILED='1')
        self.assertNotEqual(result.returncode, 0)


if __name__ == '__main__':
    unittest.main(verbosity=2)

"""Linux failure-injection tests for the workspace-local Buildx installer.

Download, checksum and Docker commands are synthetic stubs. The real pinned
binary/checksum and BuildKit cache mounts require the separate integration check.
No network, real Docker daemon, token, global config or deployment is used here.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
REVISION = 'a' * 40
MODULES = ('frontend', 'api-gateway', 'auth-service', 'orchard-service', 'analysis-service', 'inference-service')


@unittest.skipUnless(os.name == 'posix', 'The installer runs on Linux')
class BuildxSetup(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix='olivesmart-buildx-test-')
        self.addCleanup(self.temporary.cleanup)
        self.home = Path(self.temporary.name)
        self.workspace = self.home / 'workspace/olivesmart-buildx'
        self.workspace.mkdir(parents=True)
        for name in ('infra/jenkins/prepare-buildx.sh', 'infra/jenkins/build-images.sh', 'deploy/assert-gates.sh'):
            destination = self.workspace / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text((ROOT / name).read_text(), encoding='utf-8')
        bin_dir = self.home / 'bin'
        bin_dir.mkdir()
        self.log = self.home / 'calls.jsonl'
        for name in ('docker-fake', 'curl', 'sha256sum', 'git', 'uname'):
            stub = bin_dir / name
            stub.write_text('#!' + sys.executable + '''
import json,os,sys
from pathlib import Path
name=Path(sys.argv[0]).name
args=sys.argv[1:]
with open(os.environ['STUB_LOG'],'a') as f:f.write(json.dumps([name,*args])+'\\n')
if name=='uname':print('x86_64')
elif name=='git':print('a'*40)
elif name=='sha256sum':
    sys.stdin.read()
    sys.exit(int(os.environ.get('BAD_CHECKSUM','0')))
elif name=='curl':
    if os.getenv('DOWNLOAD_FAIL'):sys.exit(22)
    Path(args[args.index('--output')+1]).write_text('#!/bin/sh\\nexit 0\\n')
elif name=='docker-fake':
    if 'build' in args:
        expected=str(Path(os.environ['WORKSPACE'])/'.runtime/docker-buildx/buildx')
        assert os.environ.get('BUILDX_CONFIG')==expected,'Buildx state must stay in this workspace'
    print('Synthetic Docker command accepted')
''', encoding='utf-8')
            stub.chmod(0o755)
        self.foreign_config = self.home / '.docker/config.json'
        self.foreign_config.parent.mkdir()
        self.foreign_config.write_text('{"sentinel":"unrelated-project"}')
        self.environment = dict(os.environ, PATH=str(bin_dir) + os.pathsep + os.environ['PATH'],
                                HOME=str(self.home), JENKINS_HOME=str(self.home), WORKSPACE=str(self.workspace),
                                DOCKER_CONFIG=str(self.foreign_config.parent),
                                OLIVESMART_DOCKER_CLI=str(bin_dir / 'docker-fake'),
                                OLIVESMART_IMAGE_TAG=REVISION, STUB_LOG=str(self.log))
        self.binary = self.workspace / '.runtime/docker-buildx/cli-plugins/docker-buildx'

    def run_script(self, name, *args, **env):
        return subprocess.run(['sh', name, *args], cwd=self.workspace,
                              env={**self.environment, **env}, capture_output=True, text=True, timeout=10)

    def calls(self, tool):
        rows = [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []
        return [row[1:] for row in rows if row[0] == tool]

    def cached_plugin(self):
        self.binary.parent.mkdir(parents=True, exist_ok=True)
        self.binary.write_text('#!/bin/sh\nexit 0\n')
        self.binary.chmod(0o755)

    def gates(self):
        directory = self.workspace / 'reports/quality-gates'
        directory.mkdir(parents=True)
        for module in MODULES:
            (directory / (module + '.ok')).write_text(REVISION + '\n')

    def test_check_missing_plugin_does_not_download(self):
        result = self.run_script('infra/jenkins/prepare-buildx.sh', '--check')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls('curl'), [])
        self.assertEqual(self.calls('docker-fake'), [])

    def test_invalid_download_checksum_never_executes_docker(self):
        result = self.run_script('infra/jenkins/prepare-buildx.sh', BAD_CHECKSUM='1')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.binary.exists())
        self.assertEqual(self.calls('docker-fake'), [])
        self.assertEqual(list(self.binary.parent.glob('.buildx.*')), [])

    def test_failed_download_never_installs_plugin(self):
        self.assertNotEqual(self.run_script('infra/jenkins/prepare-buildx.sh', DOWNLOAD_FAIL='1').returncode, 0)
        self.assertFalse(self.binary.exists())
        self.assertEqual(self.calls('docker-fake'), [])

    def test_cached_checksum_mismatch_is_not_overwritten(self):
        self.cached_plugin()
        before = self.binary.read_bytes()
        self.assertNotEqual(self.run_script('infra/jenkins/prepare-buildx.sh', BAD_CHECKSUM='1').returncode, 0)
        self.assertEqual(self.binary.read_bytes(), before)
        self.assertEqual(self.calls('curl'), [])
        self.assertEqual(self.calls('docker-fake'), [])

    def test_install_and_repeat_keep_foreign_config_unchanged(self):
        self.assertEqual(self.run_script('infra/jenkins/prepare-buildx.sh').returncode, 0)
        self.assertEqual(self.run_script('infra/jenkins/prepare-buildx.sh', '--check').returncode, 0)
        self.assertEqual(len(self.calls('curl')), 1)
        expected = ['--config', str(self.workspace / '.runtime/docker-buildx'), 'buildx', 'version']
        self.assertEqual(self.calls('docker-fake'), [expected, expected])
        self.assertEqual(self.foreign_config.read_text(), '{"sentinel":"unrelated-project"}')
        self.assertFalse((self.foreign_config.parent / 'cli-plugins').exists())

    def test_missing_gate_blocks_build_before_plugin_or_docker(self):
        self.gates()
        (self.workspace / 'reports/quality-gates/auth-service.ok').unlink()
        self.assertNotEqual(self.run_script('infra/jenkins/build-images.sh').returncode, 0)
        self.assertEqual(self.calls('curl'), [])
        self.assertEqual(self.calls('docker-fake'), [])

    def test_all_six_builds_use_private_config_default_builder_and_load(self):
        self.gates()
        self.cached_plugin()
        result = self.run_script('infra/jenkins/build-images.sh')
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = [call for call in self.calls('docker-fake') if 'build' in call]
        self.assertEqual(len(calls), 6)
        for call, module in zip(calls, MODULES):
            self.assertEqual(call[:4], ['--config', str(self.workspace / '.runtime/docker-buildx'), 'buildx', 'build'])
            self.assertEqual(call[call.index('--builder') + 1], 'default')
            self.assertIn('--load', call)
            self.assertNotIn('--push', call)
            self.assertEqual(call[call.index('--tag') + 1], 'olivesmart-' + module + ':' + REVISION)

    def test_symlinked_config_is_rejected(self):
        directory = self.workspace / '.runtime'
        directory.mkdir()
        (directory / 'docker-buildx').symlink_to(self.foreign_config.parent, target_is_directory=True)
        self.assertEqual(self.run_script('infra/jenkins/prepare-buildx.sh').returncode, 2)
        self.assertEqual(self.calls('curl'), [])
        self.assertEqual(self.calls('docker-fake'), [])


if __name__ == '__main__':
    unittest.main(verbosity=2)

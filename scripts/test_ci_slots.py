"""Exercise the real shell/flock limiter with concurrent synthetic workers.

Runs on Linux with Python's standard library only. No Docker socket, Jenkins
API, token, database, application build or Sonar analysis is used.
"""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(os.name == 'posix', 'The CI limiter runs on Linux')
class CiSlots(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(shutil.which('flock'), 'Linux test image must provide flock')
        self.temporary = tempfile.TemporaryDirectory(prefix='olivesmart-slot-test-')
        self.addCleanup(self.temporary.cleanup)
        home = Path(self.temporary.name)
        self.workspace = home / 'workspace/olivesmart-slots'
        self.workspace.mkdir(parents=True)
        self.limiter = ROOT / 'infra/jenkins/with-ci-slot.sh'
        self.environment = dict(os.environ, JENKINS_HOME=str(home), WORKSPACE=str(self.workspace))
        self.metrics = self.workspace / 'metrics.json'
        self.worker = self.workspace / 'worker.py'
        self.worker.write_text('''import fcntl,json,sys,time
from pathlib import Path
path=Path(sys.argv[1])
def update(delta):
    with open(str(path)+'.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        state=json.loads(path.read_text()) if path.exists() else {'active':0,'maximum':0,'completed':0}
        state['active']+=delta
        state['maximum']=max(state['maximum'],state['active'])
        if delta<0:state['completed']+=1
        path.write_text(json.dumps(state))
update(1)
try:time.sleep(.25)
finally:update(-1)
''', encoding='utf-8')

    def call(self, *command, **environment):
        return subprocess.run(['sh', str(self.limiter), *command], cwd=self.workspace,
                              env={**self.environment, **environment},
                              capture_output=True, text=True, timeout=15)

    def concurrent_workers(self):
        with ThreadPoolExecutor(max_workers=6) as pool:
            results = list(pool.map(lambda _: self.call(sys.executable, str(self.worker), str(self.metrics)), range(6)))
        self.assertTrue(all(result.returncode == 0 for result in results), [r.stderr for r in results])
        return json.loads(self.metrics.read_text())

    def test_six_branches_run_at_most_two_commands(self):
        state = self.concurrent_workers()
        self.assertEqual(state['maximum'], 2)
        self.assertEqual(state['active'], 0)
        self.assertEqual(state['completed'], 6)

    def test_failure_is_preserved_and_releases_the_slot(self):
        result = self.call('sh', '-c', 'exit 37')
        self.assertEqual(result.returncode, 37)
        state = self.concurrent_workers()
        self.assertEqual(state['maximum'], 2)
        self.assertEqual(state['completed'], 6)

    def test_missing_command_is_rejected(self):
        self.assertEqual(self.call().returncode, 2)
        self.assertFalse((self.workspace / '.runtime/ci-slots').exists())

    def test_foreign_workspace_is_rejected(self):
        result = self.call('true', WORKSPACE=str(self.workspace.parent.parent))
        self.assertEqual(result.returncode, 2)
        self.assertFalse((self.workspace / '.runtime/ci-slots').exists())

    def test_command_must_start_at_workspace_root(self):
        nested = self.workspace / 'nested'
        nested.mkdir()
        result = self.call('true', WORKSPACE=str(nested))
        self.assertEqual(result.returncode, 2)
        self.assertFalse((nested / '.runtime').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)

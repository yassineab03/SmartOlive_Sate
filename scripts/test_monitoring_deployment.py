"""Offline tests for config bundle isolation and monitoring deployment boundaries."""
import copy
import importlib.util
import json
from pathlib import Path
import tarfile
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


def module(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'deploy/monitoring' / (name + '.py'))
    loaded = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loaded)
    return loaded


class MonitoringDeployment(unittest.TestCase):
    def test_bundle_is_deterministic_and_excludes_private_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / 'source'
            (source / 'prometheus').mkdir(parents=True)
            (source / 'prometheus/prometheus.yml').write_text('scrape_configs: []\n')
            (source / '.runtime').mkdir()
            (source / '.runtime/private.env').write_text('synthetic-private-value')
            bundler = module('bundle')
            first = bundler.build(source, root / 'one')
            second = bundler.build(source, root / 'two')
            self.assertEqual(first, second)
            self.assertEqual((root / 'one/config.tar').read_bytes(), (root / 'two/config.tar').read_bytes())
            with tarfile.open(root / 'one/config.tar') as archive:
                self.assertEqual(set(archive.getnames()), {'prometheus/prometheus.yml', 'bundle-manifest.json'})
            (source / 'prometheus/prometheus.yml').write_text('scrape_configs: [changed]\n')
            self.assertNotEqual(first, bundler.build(source, root / 'three'))

    def test_unexpected_config_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'source'
            (source / 'prometheus').mkdir(parents=True)
            (source / 'prometheus/password.txt').write_text('synthetic-only')
            with self.assertRaises(ValueError):
                module('bundle').build(source, Path(directory) / 'out')

    def test_invalid_dashboard_json_is_rejected_before_deployment(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / 'source'
            (source / 'grafana/dashboards').mkdir(parents=True)
            (source / 'grafana/dashboards/bad.json').write_text('{invalid')
            with self.assertRaises(ValueError):
                module('bundle').build(source, Path(directory) / 'out')

    def config(self):
        volumes = {'prometheus_data': {'external': True, 'name': 'olivesmart-monitoring_prometheus_data'},
                   'grafana_data': {'external': True, 'name': 'olivesmart-monitoring_grafana_data'},
                   'monitoring_config': {'external': True, 'name': 'olivesmart_monitoring_config_' + 'a' * 16},
                   'monitoring_secrets': {'external': True, 'name': 'olivesmart_monitoring_secrets_' + 'b' * 16}}
        return {'name': 'olivesmart-monitoring', 'volumes': volumes,
                'networks': {'application': {'name': 'olivesmart_default', 'external': True},
                             'default': {'name': 'olivesmart-monitoring_default'}},
                'services': {name: {'image': image, 'ports': [{'host_ip': '127.0.0.1', 'published': str(port), 'target': target}],
                                   'volumes': [{'type': 'volume', 'source': 'monitoring_config', 'read_only': True}]}
                             for name, image, port, target in [('prometheus', 'prom/prometheus:v3.17.0', 9091, 9090),
                                                               ('grafana', 'grafana/grafana:13.4.1', 3001, 3000)]}}

    def test_expected_configuration_is_accepted(self):
        self.assertEqual(len(module('validate_config').validate(self.config())), 4)

    def test_public_port_workspace_bind_and_other_project_are_rejected(self):
        for problem in ('port', 'bind', 'write', 'project', 'volume', 'network', 'image'):
            with self.subTest(problem=problem):
                value = copy.deepcopy(self.config())
                if problem == 'port': value['services']['grafana']['ports'][0]['host_ip'] = '0.0.0.0'
                if problem == 'bind': value['services']['grafana']['volumes'][0]['type'] = 'bind'
                if problem == 'write': value['services']['grafana']['volumes'][0]['read_only'] = False
                if problem == 'project': value['name'] = 'unrelated-project'
                if problem == 'volume': value['volumes']['grafana_data']['name'] = 'unrelated_data'
                if problem == 'network': value['networks']['application']['name'] = 'unrelated_default'
                if problem == 'image': value['services']['grafana']['image'] = 'unexpected/image:latest'
                with self.assertRaises(AssertionError): module('validate_config').validate(value)


if __name__ == '__main__':
    unittest.main(verbosity=2)

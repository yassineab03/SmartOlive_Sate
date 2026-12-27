"""Validate the rendered supervision configuration without printing its contents."""
import json
import re
import sys


def validate(config):
    assert config['name'] == 'olivesmart-monitoring', 'Unexpected monitoring project'
    assert set(config['services']) == {'prometheus', 'grafana'}
    assert config['networks']['application']['name'] == 'olivesmart_default'
    assert config['networks']['application']['external'] is True
    assert config['networks']['default']['name'] == 'olivesmart-monitoring_default'
    expected_ports = {'prometheus': (9091, 9090), 'grafana': (3001, 3000)}
    volumes = config['volumes']
    assert volumes['prometheus_data']['name'] == 'olivesmart-monitoring_prometheus_data'
    assert volumes['grafana_data']['name'] == 'olivesmart-monitoring_grafana_data'
    for role in ('config', 'secrets'):
        assert re.fullmatch('olivesmart_monitoring_' + role + '_[0-9a-f]{16}', volumes['monitoring_' + role]['name'])
    for role, data in volumes.items():
        assert data.get('external') is True, 'Monitoring volumes must already exist'
    for service, (published, target) in expected_ports.items():
        data = config['services'][service]
        assert data['image'] == {'prometheus': 'prom/prometheus:v3.17.0', 'grafana': 'grafana/grafana:13.4.1'}[service]
        assert not data.get('build') and not data.get('secrets')
        ports = data['ports']
        assert len(ports) == 1
        assert ports[0]['host_ip'] == '127.0.0.1'
        assert int(ports[0]['published']) == published and int(ports[0]['target']) == target
        for mount in data['volumes']:
            assert mount['type'] == 'volume', 'Jenkins workspace/host binds are forbidden'
            if mount['source'].startswith('monitoring_'):
                assert mount['read_only'], 'Configuration and secrets must be read-only'
    return [volumes[n]['name'] for n in sorted(volumes)]


if __name__ == '__main__':
    try:
        for name in validate(json.load(sys.stdin)):
            print(name)
    except (AssertionError, KeyError, ValueError):
        print('STOP: monitoring configuration violated deployment constraints; details hidden.', file=sys.stderr)
        raise SystemExit(1) from None

"""Read-only local monitoring smoke check; never prints passwords or API bodies."""
import base64
import json
from pathlib import Path
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
SERVICES = {'api-gateway': 8080, 'auth-service': 8081,
            'orchard-service': 8082, 'analysis-service': 8083,
            'inference-service': 8000}


def request(url, username=None, password=None):
    headers = {}
    if username is not None:
        headers['Authorization'] = 'Basic ' + base64.b64encode((username + ':' + password).encode()).decode()
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=10) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, b''
    except urllib.error.URLError:
        raise RuntimeError('A local monitoring endpoint is unavailable; details hidden') from None


def main():
    collector = (ROOT / '.runtime/monitoring/metrics-password.txt').read_text().strip()
    grafana = (ROOT / '.runtime/monitoring/grafana-password.txt').read_text().strip()
    expected = set(SERVICES) | {'prometheus'}
    ready = None
    for _ in range(24):
        code, body = request('http://127.0.0.1:9091/api/v1/targets')
        assert code == 200, 'Prometheus API unavailable'
        targets = json.loads(body)['data']['activeTargets']
        assert len(targets) == 6, 'Only the six OliveSmart targets must be configured'
        ready = {t['labels']['service']: t['health'] for t in targets}
        if set(ready) == expected and all(v == 'up' for v in ready.values()):
            break
        time.sleep(5)
    assert set(ready) == expected and all(v == 'up' for v in ready.values()), 'Some OliveSmart targets are DOWN'
    for service, port in SERVICES.items():
        path = '/metrics' if service == 'inference-service' else '/actuator/prometheus'
        url = f'http://127.0.0.1:{port}' + path
        assert request(url)[0] == 401, service + ': metrics must require collector authentication'
        assert request(url, 'prometheus', 'wrong-password')[0] == 401, service + ': wrong password must be refused'
        status, body = request(url, 'prometheus', collector)
        assert status == 200 and b'# HELP' in body, service + ': invalid metrics response'
        assert collector.encode() not in body, 'Secret must not appear in metrics'
        if service != 'inference-service':
            business = '/api/auth/me' if service == 'auth-service' else '/api/parcels'
            assert request(f'http://127.0.0.1:{port}' + business, 'prometheus', collector)[0] in (401, 403), service + ': collector must not access business APIs'
        health = '/health' if service == 'inference-service' else '/actuator/health'
        assert request(f'http://127.0.0.1:{port}' + health)[0] == 200
    assert request('http://127.0.0.1:3001/api/health')[0] == 200
    status, body = request('http://127.0.0.1:3001/api/datasources/uid/olivesmart-prometheus/health', 'admin', grafana)
    assert status == 200 and json.loads(body)['status'] == 'OK', 'Grafana cannot query Prometheus'
    status, body = request('http://127.0.0.1:3001/api/dashboards/uid/olivesmart-overview', 'admin', grafana)
    assert status == 200 and len(json.loads(body)['dashboard']['panels']) == 11, 'Provisioned dashboard unavailable'
    print(json.dumps({'targets': ready, 'collectorAuthentication': 'verified',
                      'businessAccessDenied': True, 'grafanaDatasource': 'OK', 'dashboardPanels': 11}))


if __name__ == '__main__':
    main()

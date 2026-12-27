"""Run inside the monitoring network. Credentials are read from environment only."""
import base64
import json
import os
import time
import urllib.request


def get(url, auth=False):
    headers = {}
    if auth:
        password = os.environ['OLIVESMART_GRAFANA_PASSWORD']
        headers['Authorization'] = 'Basic ' + base64.b64encode(('admin:' + password).encode()).decode()
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=10) as response:
        return json.load(response)


def main():
    expected = {'api-gateway', 'auth-service', 'orchard-service', 'analysis-service', 'inference-service', 'prometheus'}
    for _ in range(24):
        targets = get('http://prometheus:9090/api/v1/targets')['data']['activeTargets']
        if len(targets) == 6 and {t['labels']['service'] for t in targets} == expected and all(t['health'] == 'up' for t in targets):
            break
        time.sleep(5)
    else:
        raise RuntimeError('Some OliveSmart monitoring targets are not UP')
    assert get('http://grafana:3000/api/health')['database'] == 'ok'
    assert get('http://grafana:3000/api/datasources/uid/olivesmart-prometheus/health', True)['status'] == 'OK'
    assert get('http://grafana:3000/api/dashboards/uid/olivesmart-overview', True)['dashboard']['panels']
    print('PASS: six targets UP; Grafana datasource and provisioned dashboard verified.')


if __name__ == '__main__':
    try:
        main()
    except Exception:
        print('STOP: monitoring verification failed; response details hidden.')
        raise SystemExit(1) from None

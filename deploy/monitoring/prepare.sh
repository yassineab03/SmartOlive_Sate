#!/bin/sh
set +x
set -eu
: "${OLIVESMART_DOCKER_CLI:?Verified Docker CLI required}"
: "${MONITORING_ENV_FILE:?Bind olivesmart-monitoring-env first}"
test -r "$MONITORING_ENV_FILE" || exit 1

# No privileged mode or Docker socket is passed to the Python helper.
sh infra/jenkins/run-tool.sh python python deploy/monitoring/bundle.py
. ./.runtime/monitoring-deploy/config.env
export OLIVESMART_MONITORING_CONFIG_VOLUME OLIVESMART_MONITORING_CONFIG_SHA
role=$OLIVESMART_MONITORING_CONFIG_VOLUME
if "$OLIVESMART_DOCKER_CLI" volume inspect "$role" >/dev/null 2>&1; then
    actual=$("$OLIVESMART_DOCKER_CLI" volume inspect "$role" --format '{{index .Labels "com.olivesmart.config-sha256"}}')
    [ "$actual" = "$OLIVESMART_MONITORING_CONFIG_SHA" ] || { echo 'Configuration volume ownership mismatch.' >&2; exit 1; }
else
    "$OLIVESMART_DOCKER_CLI" volume create --label com.olivesmart.role=monitoring-config \
        --label "com.olivesmart.config-sha256=$OLIVESMART_MONITORING_CONFIG_SHA" "$role" >/dev/null
    "$OLIVESMART_DOCKER_CLI" run --rm --pull=never --network none --user 0 -i \
        --mount "type=volume,source=$role,target=/bundle" \
        --entrypoint python olivesmart-ci-python:1 -c \
        'import sys,tarfile; tarfile.open(fileobj=sys.stdin.buffer,mode="r|*").extractall("/bundle",filter="data")' \
        < .runtime/monitoring-deploy/config.tar
fi
"$OLIVESMART_DOCKER_CLI" run --rm --pull=never --network none --read-only \
    -e "EXPECTED_CONFIG_SHA=$OLIVESMART_MONITORING_CONFIG_SHA" \
    --mount "type=volume,source=$role,target=/bundle,readonly" \
    --entrypoint python olivesmart-ci-python:1 -c '
import hashlib,json,os
from pathlib import Path
p=Path("/bundle"); hashes=json.loads((p/"bundle-manifest.json").read_text())
assert hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()==os.environ["EXPECTED_CONFIG_SHA"]
assert all(hashlib.sha256((p/n).read_bytes()).hexdigest()==h for n,h in hashes.items())
'
"$OLIVESMART_DOCKER_CLI" compose --env-file "$MONITORING_ENV_FILE" --project-name olivesmart-monitoring \
    -f compose.monitoring.yaml -f compose.monitoring.deploy.yaml config --format json \
    > .runtime/monitoring-deploy/compose.json
"$OLIVESMART_DOCKER_CLI" run --rm --pull=never --network none -i --entrypoint python \
    olivesmart-ci-python:1 -c "$(cat deploy/monitoring/validate_config.py)" \
    < .runtime/monitoring-deploy/compose.json > .runtime/monitoring-deploy/volumes.txt
while IFS= read -r volume; do
    "$OLIVESMART_DOCKER_CLI" volume inspect "$volume" >/dev/null
    case "$volume" in olivesmart_monitoring_secrets_*) secret_volume=$volume ;; esac
done < .runtime/monitoring-deploy/volumes.txt
for image in prom/prometheus:v3.17.0 grafana/grafana:13.4.1; do
    "$OLIVESMART_DOCKER_CLI" image inspect "$image" >/dev/null
done
: "${secret_volume:?Monitoring secret volume is missing}"
"$OLIVESMART_DOCKER_CLI" run --rm --pull=never --network none \
    --mount "type=volume,source=$role,target=/etc/prometheus,volume-subpath=prometheus,readonly" \
    --mount "type=volume,source=$secret_volume,target=/run/secrets,readonly" \
    --entrypoint /bin/promtool prom/prometheus:v3.17.0 check config /etc/prometheus/prometheus.yml
echo 'PASS: monitoring configuration and existing volumes/images validated; no application changed.'

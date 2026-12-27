#!/bin/sh
set +x
set -eu
sh deploy/assert-gates.sh
: "${OLIVESMART_DOCKER_CLI:?Verified Docker CLI required}"
: "${MONITORING_ENV_FILE:?Bind olivesmart-monitoring-env first}"
. ./.runtime/monitoring-deploy/config.env
export OLIVESMART_MONITORING_CONFIG_VOLUME
"$OLIVESMART_DOCKER_CLI" compose --env-file "$MONITORING_ENV_FILE" --project-name olivesmart-monitoring \
    -f compose.monitoring.yaml -f compose.monitoring.deploy.yaml \
    up -d --no-build --pull never --wait --wait-timeout 180 prometheus grafana
"$OLIVESMART_DOCKER_CLI" run --rm --pull=never --network olivesmart-monitoring_default \
    --env-file "$MONITORING_ENV_FILE" -i --entrypoint python olivesmart-ci-python:1 \
    - < deploy/monitoring/verify.py
echo 'PASS: OliveSmart monitoring is healthy and collects all five application services.'

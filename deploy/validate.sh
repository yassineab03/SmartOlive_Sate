#!/bin/sh
# Validate the deployment only. Application startup is a later pipeline stage.
set -eu
set +x
: "${ENV_FILE:?Bind the olivesmart-env Secret file credential first}"
test -r "$ENV_FILE" || { echo 'Deployment credential file is not readable.' >&2; exit 1; }
: "${MONITORING_ENV_FILE:?Bind the olivesmart-monitoring-env Secret file credential first}"
test -r "$MONITORING_ENV_FILE" || { echo 'Monitoring credential is not readable.' >&2; exit 1; }
docker_cli=${OLIVESMART_DOCKER_CLI:-/var/jenkins_home/tools/tp30-27.5.1/bin/docker}
"$docker_cli" compose --env-file "$ENV_FILE" --env-file "$MONITORING_ENV_FILE" --project-name olivesmart \
  -f compose.yaml -f compose.full.yaml -f compose.deploy.yaml -f compose.metrics.deploy.yaml --profile full config --quiet
echo 'PASS: OliveSmart deployment configuration is valid; no service was changed.'

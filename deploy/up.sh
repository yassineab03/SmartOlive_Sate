#!/bin/sh
set +x
set -eu
sh deploy/assert-gates.sh
: "${ENV_FILE:?Bind the OliveSmart deployment credential}"
: "${OLIVESMART_DOCKER_CLI:?Verified Docker CLI is required}"
export OLIVESMART_COMPOSE_PROJECT=olivesmart OLIVESMART_IMAGE_PREFIX=olivesmart
sh deploy/validate.sh
for module in frontend api-gateway auth-service orchard-service analysis-service inference-service; do
  "$OLIVESMART_DOCKER_CLI" image inspect "olivesmart-$module:$OLIVESMART_IMAGE_TAG" --format '{{.Id}}' >/dev/null
done
# No down, prune, remove-orphans or volume removal. Never build/pull during deployment.
"$OLIVESMART_DOCKER_CLI" compose --env-file "$ENV_FILE" --env-file "$MONITORING_ENV_FILE" --project-name olivesmart \
  -f compose.yaml -f compose.full.yaml -f compose.deploy.yaml -f compose.metrics.deploy.yaml --profile full \
  up -d --no-build --pull never --wait --wait-timeout 300 \
  postgres auth-service orchard-service inference-service analysis-service api-gateway frontend
echo 'PASS: OliveSmart services reached their configured healthchecks.'

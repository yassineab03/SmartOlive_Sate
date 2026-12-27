#!/bin/sh
# Run from the checkout root inside the trusted OliveSmart Linux Jenkins job.
set +x
set -eu
module=${1:-}
case "$module" in
  frontend|inference-service) ;;
  api-gateway|auth-service|orchard-service|analysis-service)
    [ -d "backend/$module/target/classes" ] || {
      echo 'Compile the Java service before its analysis.' >&2; exit 2;
    }
    ;;
  *) echo 'Unknown OliveSmart module.' >&2; exit 2 ;;
esac
: "${SONAR_TOKEN:?Bind the project-specific Jenkins Secret text credential}"
SONAR_HOST_URL=${SONAR_HOST_URL:-http://host.docker.internal:9999}
export SONAR_HOST_URL SONAR_TOKEN
: "${OLIVESMART_IMAGE_TAG:?Bind the checked-out commit before analysis}"
mkdir -p reports/quality-gates
receipt="reports/quality-gates/$module.ok"
rm -f "$receipt"
sh infra/jenkins/run-tool.sh sonar sonar-scanner \
  "-Dproject.settings=infra/sonar/$module.properties" \
  -Dsonar.qualitygate.wait=true -Dsonar.qualitygate.timeout=600
# The scanner returns zero only after the associated Quality Gate succeeds.
# An error or timeout exits above and leaves no success receipt.
printf '%s\n' "$OLIVESMART_IMAGE_TAG" > "$receipt"

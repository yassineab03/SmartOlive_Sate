#!/bin/sh
set -eu
set +x
: "${WORKSPACE:?Jenkins workspace is required}"
: "${OLIVESMART_IMAGE_TAG:?The checked-out revision is required}"
[ "$(pwd -P)" = "$WORKSPACE" ] || { echo 'Run from the checkout root.' >&2; exit 2; }
[ "$(git remote get-url origin)" = 'https://github.com/yassineab03/SmartOlive_Sate.git' ] || {
  echo 'Unexpected repository; refusing credentials and deployment.' >&2; exit 2;
}
[ "$(git rev-parse HEAD)" = "$(git rev-parse refs/remotes/origin/dev)" ] || {
  echo 'Checkout does not match origin/dev.' >&2; exit 2;
}
[ "$(git rev-parse HEAD)" = "$OLIVESMART_IMAGE_TAG" ] || exit 2
test -x "$OLIVESMART_DOCKER_CLI"
test -x "$OLIVESMART_MAVEN"
command -v flock >/dev/null 2>&1
"$OLIVESMART_DOCKER_CLI" info --format '{{.OSType}}' | grep -qx linux
"$OLIVESMART_MAVEN" --version
for image in olivesmart-ci-frontend:1 olivesmart-ci-python:1 olivesmart-ci-sonar:1; do
  "$OLIVESMART_DOCKER_CLI" image inspect "$image" --format '{{.Id}}' >/dev/null
done
mkdir -p reports/quality-gates
# Only receipts belonging to this checkout are removed; never application volumes.
for module in frontend inference-service api-gateway auth-service orchard-service analysis-service; do
  rm -f "reports/quality-gates/$module.ok"
done
echo 'PASS: trusted dev checkout and existing Linux tools verified.'

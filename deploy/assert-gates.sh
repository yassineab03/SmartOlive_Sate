#!/bin/sh
set -eu
: "${OLIVESMART_IMAGE_TAG:?Checked-out commit is required}"
case "$OLIVESMART_IMAGE_TAG" in *[!0-9a-f]*|'') echo 'Invalid commit revision.' >&2; exit 2 ;; esac
[ "${#OLIVESMART_IMAGE_TAG}" -eq 40 ] || exit 2
[ "$(git rev-parse HEAD)" = "$OLIVESMART_IMAGE_TAG" ] || {
  echo 'Checkout changed after analysis.' >&2; exit 1;
}
[ "$(git rev-parse refs/remotes/origin/dev)" = "$OLIVESMART_IMAGE_TAG" ] || {
  echo 'Deployment is restricted to origin/dev.' >&2; exit 1;
}
for module in frontend inference-service api-gateway auth-service orchard-service analysis-service; do
  receipt="reports/quality-gates/$module.ok"
  [ -f "$receipt" ] && [ "$(cat "$receipt")" = "$OLIVESMART_IMAGE_TAG" ] || {
    echo "Deployment blocked: missing or stale Quality Gate for $module." >&2; exit 1;
  }
done
echo 'PASS: all six successful Quality Gates belong to this dev commit.'

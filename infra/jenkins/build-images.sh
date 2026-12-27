#!/bin/sh
set -eu
sh deploy/assert-gates.sh
: "${OLIVESMART_DOCKER_CLI:?Verified Docker CLI is required}"
# Keep image builds sequential on the current host; tests and Sonar use two branches.
for module in frontend api-gateway auth-service orchard-service analysis-service inference-service; do
  case "$module" in
    frontend) context=frontend ;;
    inference-service) context=ai/inference-service ;;
    *) context="backend/$module" ;;
  esac
  "$OLIVESMART_DOCKER_CLI" build --tag "olivesmart-$module:$OLIVESMART_IMAGE_TAG" "$context"
done

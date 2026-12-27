#!/bin/sh
set -eu
mkdir -p reports
cd frontend
sh ../infra/jenkins/run-tool.sh frontend sh -ec '
  npm ci
  npm run typecheck
  npm run lint
  npm run build
  PLAYWRIGHT_JUNIT_OUTPUT_FILE=../reports/frontend-tests.xml \
    npm test -- --workers=2 --reporter=line,junit
'

#!/bin/sh
set -eu
sh infra/jenkins/run-tool.sh python python scripts/check_structure.py
sh infra/jenkins/run-tool.sh python python scripts/test_pipeline_guards.py
sh infra/jenkins/run-tool.sh python python scripts/test_monitoring_deployment.py
sh infra/jenkins/run-tool.sh python python scripts/test_ci_slots.py
sh infra/jenkins/run-tool.sh python python scripts/test_buildx_setup.py
sh infra/jenkins/run-tool.sh python python -m pytest ai/inference-service/tests \
  -q -p no:cacheprovider --junitxml=reports/inference-tests.xml \
  --cov=ai/inference-service/app --cov-report=xml:reports/inference-coverage.xml

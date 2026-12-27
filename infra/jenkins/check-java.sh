#!/bin/sh
set -eu
module=${1:-}
case "$module" in api-gateway|auth-service|orchard-service|analysis-service) ;;
  *) echo 'Unknown Java service.' >&2; exit 2 ;; esac
: "${WORKSPACE:?Jenkins workspace is required}"
: "${OLIVESMART_MAVEN:?Verified Maven installation is required}"
# Dedicated repositories keep OliveSmart out of other projects' Maven caches.
repository="$WORKSPACE/.runtime/maven/$module"
export JAVA_TOOL_OPTIONS='-Xmx768m -XX:ActiveProcessorCount=2'
"$OLIVESMART_MAVEN" -B -ntp -f "backend/$module/pom.xml" \
  "-Dmaven.repo.local=$repository" -DfailIfNoTests=true \
  -DskipTests=false -Dmaven.test.failure.ignore=false \
  clean org.jacoco:jacoco-maven-plugin:0.8.14:prepare-agent verify \
  org.jacoco:jacoco-maven-plugin:0.8.14:report \
  org.apache.maven.plugins:maven-dependency-plugin:3.8.1:copy-dependencies \
  -DoutputDirectory=target/sonar-libraries
test -s "backend/$module/target/site/jacoco/jacoco.xml"

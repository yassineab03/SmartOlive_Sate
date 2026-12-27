#!/bin/sh
# Linux Jenkins + Docker Desktop: mount only this build's workspace subdirectory.
set -eu

tool=${1:-}
if [ "$#" -gt 0 ]; then shift; fi
case "$tool" in
  frontend) image=olivesmart-ci-frontend:1 ;;
  python) image=olivesmart-ci-python:1 ;;
  sonar) image=olivesmart-ci-sonar:1 ;;
  *) echo 'Usage: sh infra/jenkins/run-tool.sh frontend|python|sonar command [arguments...]' >&2; exit 2 ;;
esac
[ "$#" -gt 0 ] || { echo 'A command is required.' >&2; exit 2; }
: "${WORKSPACE:?Run this command from an OliveSmart Jenkins workspace}"
jenkins_home=${JENKINS_HOME:-/var/jenkins_home}
case "$WORKSPACE" in "$jenkins_home"/workspace/*) ;; *) echo 'Workspace must be inside the Jenkins home workspace directory.' >&2; exit 2 ;; esac
relative=${WORKSPACE#"$jenkins_home"/}
case "$relative" in workspace/?*) ;; *) echo 'A build-specific workspace is required.' >&2; exit 2 ;; esac
case "$relative" in *','*|*'..'*|*'//'*|*'/./'*|*'/.'|*'
'*) echo 'Unsupported workspace path.' >&2; exit 2 ;; esac
current=$(pwd -P)
case "$current" in
  "$WORKSPACE") directory=/workspace ;;
  "$WORKSPACE"/*) directory=/workspace/${current#"$WORKSPACE"/} ;;
  *) echo 'Run the command inside WORKSPACE.' >&2; exit 2 ;;
esac
docker_cli=${OLIVESMART_DOCKER_CLI:-/var/jenkins_home/tools/tp30-27.5.1/bin/docker}
volume=${OLIVESMART_JENKINS_VOLUME:-jenkins_home}

# No privileged mode or Docker socket is passed to the tool containers.
# Passing environment variable names avoids putting secret values in arguments.
set -- "$image" -c 'mkdir -p "$HOME"; exec "$@"' sh "$@"
if [ "$tool" = sonar ]; then set -- -e SONAR_HOST_URL -e SONAR_TOKEN "$@"; fi
exec "$docker_cli" run --rm --init --pull=never \
  --user "$(id -u):$(id -g)" \
  --cpus "${OLIVESMART_CI_CPUS:-2}" --memory "${OLIVESMART_CI_MEMORY:-2g}" --shm-size 512m \
  --mount "type=volume,source=$volume,target=/workspace,volume-subpath=$relative" \
  --workdir "$directory" --entrypoint /bin/sh \
  -e CI=true -e HOME=/tmp/olivesmart-ci-home \
  -e SONAR_USER_HOME=/tmp/olivesmart-ci-home/.sonar \
  "$@"

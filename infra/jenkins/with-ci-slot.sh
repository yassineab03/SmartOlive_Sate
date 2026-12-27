#!/bin/sh
# Keep all six graph lanes visible while running at most two heavy commands.
# Locks belong only to this workspace, never to Jenkins global configuration.
set -eu
[ "$#" -gt 0 ] || { echo 'An OliveSmart CI command is required.' >&2; exit 2; }
: "${WORKSPACE:?Run inside an OliveSmart Jenkins workspace}"
jenkins_home=${JENKINS_HOME:-/var/jenkins_home}
case "$WORKSPACE" in "$jenkins_home"/workspace/?*) ;;
  *) echo 'A build-specific Jenkins workspace is required.' >&2; exit 2 ;; esac
case "$WORKSPACE" in *'..'*|*'//'*|*'/./'*|*'/.')
  echo 'Unsupported workspace path.' >&2; exit 2 ;; esac
[ "$(pwd -P)" = "$WORKSPACE" ] || { echo 'Run from the workspace root.' >&2; exit 2; }
command -v flock >/dev/null 2>&1 || { echo 'flock is required on the Linux Jenkins node.' >&2; exit 2; }
directory="$WORKSPACE/.runtime/ci-slots"
mkdir -p "$directory"
echo 'Waiting for an OliveSmart execution slot (maximum 2).'
while :; do
  for slot in 1 2; do
    exec 9>"$directory/slot-$slot.lock"
    if flock -n 9; then
      echo "Acquired OliveSmart execution slot $slot/2."
      # The parent shell keeps FD 9 open while the command runs. On failure,
      # set -e preserves its exit code and the OS releases the file lock.
      "$@"
      exit 0
    else
      status=$?
      exec 9>&-
      [ "$status" -eq 1 ] || exit "$status"
    fi
  done
  sleep 1
done

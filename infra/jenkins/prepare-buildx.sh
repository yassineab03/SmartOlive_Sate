#!/bin/sh
# Install/check only this checkout's Docker CLI plugin. No global Docker config.
set +x
set -eu
mode=${1:-install}
case "$mode" in install|--check) ;; *) echo 'Usage: prepare-buildx.sh [install|--check]' >&2; exit 2 ;; esac
: "${WORKSPACE:?Run inside the OliveSmart Jenkins workspace}"
: "${OLIVESMART_DOCKER_CLI:?Verified Docker CLI is required}"
jenkins_home=${JENKINS_HOME:-/var/jenkins_home}
case "$WORKSPACE" in "$jenkins_home"/workspace/?*) ;;
  *) echo 'A build-specific Jenkins workspace is required.' >&2; exit 2 ;; esac
case "$WORKSPACE" in *'..'*|*'//'*|*'/./'*|*'/.') echo 'Unsupported workspace path.' >&2; exit 2 ;; esac
[ "$(pwd -P)" = "$WORKSPACE" ] || { echo 'Run from the workspace root.' >&2; exit 2; }
version=v0.39.1
case "$(uname -m)" in
  x86_64)
    architecture=amd64
    checksum=903090816da68f8bc1a2ff5346dd163a5adacfce4548d003c75df42cd47a9bf4 ;;
  aarch64|arm64)
    architecture=arm64
    checksum=05c88e0f9152825e609a1cdb391faf14d5f94d23d071eaecb87bae69d98da8b8 ;;
  *) echo 'Unsupported Buildx architecture.' >&2; exit 2 ;;
esac
config="$WORKSPACE/.runtime/docker-buildx"
plugins="$config/cli-plugins"
binary="$plugins/docker-buildx"
for path in "$WORKSPACE/.runtime" "$config" "$plugins" "$binary"; do
  [ ! -L "$path" ] || { echo 'Refusing a symlink in the local Buildx installation.' >&2; exit 2; }
done
command -v sha256sum >/dev/null
if [ ! -f "$binary" ]; then
  [ "$mode" = install ] || { echo 'OliveSmart Buildx is missing; run the preparation stage first.' >&2; exit 1; }
  command -v curl >/dev/null
  umask 077
  mkdir -p "$plugins"
  temporary=$(mktemp "$plugins/.buildx.XXXXXX")
  trap 'rm -f "$temporary"' EXIT
  trap 'exit 130' HUP INT TERM
  curl --fail --silent --show-error --location --proto '=https' --proto-redir '=https' \
    --tlsv1.2 --connect-timeout 20 --max-time 300 --retry 3 \
    --output "$temporary" \
    "https://github.com/docker/buildx/releases/download/$version/buildx-$version.linux-$architecture"
  printf '%s  %s\n' "$checksum" "$temporary" | sha256sum --check --status || {
    echo 'Buildx download checksum mismatch; refusing execution.' >&2; exit 1;
  }
  chmod 755 "$temporary"
  mv "$temporary" "$binary"
  trap - EXIT HUP INT TERM
fi
printf '%s  %s\n' "$checksum" "$binary" | sha256sum --check --status || {
  echo 'Cached Buildx checksum mismatch; refusing execution.' >&2; exit 1;
}
[ -x "$binary" ] || { echo 'Local Buildx is not executable.' >&2; exit 1; }
"$OLIVESMART_DOCKER_CLI" --config "$config" buildx version
echo "PASS: verified Buildx $version in this OliveSmart workspace only."

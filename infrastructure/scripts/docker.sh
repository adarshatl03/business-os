#!/usr/bin/env bash
# Resolve a working Docker CLI. WSL integration may be disabled even when
# Docker Desktop is running on Windows.
set -euo pipefail

if docker info >/dev/null 2>&1; then
  exec docker "$@"
fi

WIN_DOCKER="/mnt/c/Program Files/Docker/Docker/resources/bin/docker.exe"
if [[ -x "$WIN_DOCKER" ]] && "$WIN_DOCKER" info >/dev/null 2>&1; then
  exec "$WIN_DOCKER" "$@"
fi

echo "Docker engine is not reachable from this environment." >&2
echo "Start Docker Desktop and retry, or enable WSL integration." >&2
exit 1

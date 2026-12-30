#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
COMPOSE_FILE="$ROOT/infrastructure/compose.yaml"
DOCKER="$ROOT/infrastructure/scripts/docker.sh"

if docker info >/dev/null 2>&1; then
  exec docker compose -f "$COMPOSE_FILE" "$@"
fi

WIN_DOCKER="/mnt/c/Program Files/Docker/Docker/resources/bin/docker.exe"
if [[ -x "$WIN_DOCKER" ]] && "$WIN_DOCKER" info >/dev/null 2>&1; then
  WIN_COMPOSE="$(wslpath -w "$COMPOSE_FILE")"
  exec "$WIN_DOCKER" compose -f "$WIN_COMPOSE" "$@"
fi

echo "Docker Compose is not reachable from this environment." >&2
exit 1

#!/usr/bin/env bash
# Start the local/CI S3-compatible emulator and create a private environment bucket.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

REQUESTED_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-}"
if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi
if [[ -n "$REQUESTED_SETTINGS_MODULE" ]]; then
  export DJANGO_SETTINGS_MODULE="$REQUESTED_SETTINGS_MODULE"
fi

export DJANGO_SECRET_KEY="${DJANGO_SECRET_KEY:?'Set DJANGO_SECRET_KEY before ensuring object storage.'}"
export DJANGO_ALLOWED_HOSTS="${DJANGO_ALLOWED_HOSTS:-localhost,127.0.0.1}"
export OBJECT_STORAGE_ENDPOINT="${OBJECT_STORAGE_ENDPOINT:-http://127.0.0.1:8333}"
export OBJECT_STORAGE_ACCESS_KEY="${OBJECT_STORAGE_ACCESS_KEY:-businessos}"
export OBJECT_STORAGE_SECRET_KEY="${OBJECT_STORAGE_SECRET_KEY:-businessos-local-storage}"

"$ROOT/infrastructure/scripts/compose.sh" up -d object_storage

echo "Waiting for object storage health..."
for _ in $(seq 1 40); do
  if curl -fsS --connect-timeout 1 --max-time 2 "${OBJECT_STORAGE_ENDPOINT}/healthz" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done
curl -fsS --connect-timeout 1 --max-time 2 "${OBJECT_STORAGE_ENDPOINT}/healthz" >/dev/null

if [[ ! -x apps/api/.venv/bin/python ]]; then
  echo "Create apps/api/.venv and install requirements first." >&2
  exit 1
fi

export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings_local}"
apps/api/.venv/bin/python apps/api/manage.py ensure_private_bucket

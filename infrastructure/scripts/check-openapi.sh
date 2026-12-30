#!/usr/bin/env bash
# Fail if the committed OpenAPI document drifts from the generated schema.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

export DJANGO_SECRET_KEY="${DJANGO_SECRET_KEY:?'Set DJANGO_SECRET_KEY before checking OpenAPI.'}"
export DJANGO_ALLOWED_HOSTS="${DJANGO_ALLOWED_HOSTS:-localhost,127.0.0.1}"
export DATABASE_URL="${DATABASE_URL:?'Set DATABASE_URL to PostgreSQL before checking OpenAPI.'}"
export DJANGO_SETTINGS_MODULE=config.settings_test

TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT

(
  cd apps/api
  .venv/bin/python manage.py export_openapi --output "$TMP"
)

if ! diff -u contracts/openapi.v1.json "$TMP"; then
  echo "OpenAPI contract drift detected. Run: cd apps/api && .venv/bin/python manage.py export_openapi" >&2
  exit 1
fi

echo "OpenAPI contract matches generated schema."

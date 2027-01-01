#!/usr/bin/env bash
# Run lint, formatting, type checks, frontend tests and PostgreSQL Pytest.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

export DJANGO_SECRET_KEY="${DJANGO_SECRET_KEY:?'Set DJANGO_SECRET_KEY before running checks.'}"
export DJANGO_ALLOWED_HOSTS="${DJANGO_ALLOWED_HOSTS:-localhost,127.0.0.1}"
export DATABASE_URL="${DATABASE_URL:?'Set DATABASE_URL to PostgreSQL before running checks.'}"
export DJANGO_SETTINGS_MODULE=config.settings_test

if [[ ! -x apps/api/.venv/bin/python ]]; then
  echo "Create apps/api/.venv and install requirements-dev.txt first." >&2
  exit 1
fi

echo "== Private object storage =="
"$ROOT/infrastructure/scripts/ensure-object-storage.sh"

echo "== API ruff =="
apps/api/.venv/bin/ruff check apps/api
apps/api/.venv/bin/ruff format --check apps/api

echo "== API pytest (PostgreSQL) =="
(
  cd apps/api
  .venv/bin/pytest
)

echo "== Web lint / format / typecheck / unit tests =="
(
  cd apps/web
  npm run lint
  npm run format:check
  npm run typecheck
  npm run test
)

echo "== OpenAPI contract =="
"$ROOT/infrastructure/scripts/check-openapi.sh"

echo "All configured checks passed."

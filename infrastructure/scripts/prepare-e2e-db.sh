#!/usr/bin/env bash
# Recreate and migrate the isolated local/CI e2e database. Does not touch production.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

export DJANGO_SECRET_KEY="${DJANGO_SECRET_KEY:?'Set DJANGO_SECRET_KEY before preparing the e2e database.'}"
export DJANGO_ALLOWED_HOSTS="${DJANGO_ALLOWED_HOSTS:-localhost,127.0.0.1}"
export DATABASE_URL="${DATABASE_URL:?'Set DATABASE_URL to PostgreSQL before preparing the e2e database.'}"

if [[ ! -x apps/api/.venv/bin/python ]]; then
  echo "Create apps/api/.venv and install requirements first." >&2
  exit 1
fi

# shellcheck disable=SC1091
source "$ROOT/infrastructure/scripts/ensure-mfa-key.sh"

apps/api/.venv/bin/python - <<'PY'
import os
from urllib.parse import urlparse, urlunparse

import psycopg

parsed = urlparse(os.environ["DATABASE_URL"])
admin_url = urlunparse(parsed._replace(path="/businessos"))
with psycopg.connect(admin_url, autocommit=True) as conn:
    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT pg_terminate_backend(pid)
            FROM pg_stat_activity
            WHERE datname = 'businessos_e2e' AND pid <> pg_backend_pid()
            """
        )
        cursor.execute("DROP DATABASE IF EXISTS businessos_e2e")
        cursor.execute("CREATE DATABASE businessos_e2e")
        print("Recreated isolated database businessos_e2e")
PY

E2E_DATABASE_URL="$(
  apps/api/.venv/bin/python - <<'PY'
from urllib.parse import urlparse, urlunparse
import os
parsed = urlparse(os.environ["DATABASE_URL"])
print(urlunparse(parsed._replace(path="/businessos_e2e")))
PY
)"

export DATABASE_URL="$E2E_DATABASE_URL"
export DJANGO_SETTINGS_MODULE=config.settings_local
apps/api/.venv/bin/python apps/api/manage.py migrate
(
  cd apps/api
  .venv/bin/python - <<'PY'
import django

django.setup()
from tenancy.db_roles import grant_runtime_on_current_database

grant_runtime_on_current_database()
PY
)
apps/api/.venv/bin/python apps/api/manage.py seed_synthetic
echo "Isolated e2e database businessos_e2e is ready."

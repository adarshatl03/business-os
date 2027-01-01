#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

if [[ ! -f .env ]]; then
  echo "Copy .env.example to .env before starting local services." >&2
  exit 1
fi

set -a
# shellcheck disable=SC1091
source .env
set +a

"$ROOT/infrastructure/scripts/compose.sh" up -d db object_storage

echo "Waiting for PostgreSQL health..."
for _ in $(seq 1 30); do
  if "$ROOT/infrastructure/scripts/compose.sh" exec -T db pg_isready -U businessos -d businessos >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

"$ROOT/infrastructure/scripts/compose.sh" exec -T db pg_isready -U businessos -d businessos

python3 - <<'PY'
import os, socket, sys
from urllib.parse import urlparse
url = os.environ.get("DATABASE_URL", "")
parsed = urlparse(url)
host = parsed.hostname or "127.0.0.1"
port = parsed.port or 5432
sock = socket.socket()
sock.settimeout(3)
try:
    sock.connect((host, port))
except OSError as exc:
    print(f"PostgreSQL is not reachable at {host}:{port}: {exc}", file=sys.stderr)
    sys.exit(1)
finally:
    sock.close()
print(f"PostgreSQL is reachable at {host}:{port}")
PY

if [[ ! -x apps/api/.venv/bin/python ]]; then
  python3 -m venv apps/api/.venv
  apps/api/.venv/bin/pip install -r apps/api/requirements-dev.txt
fi

DB_NAME="$(
  python3 - <<'PY'
from urllib.parse import urlparse
import os
path = urlparse(os.environ.get("DATABASE_URL", "")).path.lstrip("/")
if not path:
    raise SystemExit("DATABASE_URL must include a database name.")
print(path)
PY
)"
SCHEMA_STATE="$(
  "$ROOT/infrastructure/scripts/compose.sh" exec -T db \
    psql -U businessos -d "$DB_NAME" -tAc \
    "SELECT CASE WHEN to_regclass('public.identity_user') IS NULL AND to_regclass('public.auth_user') IS NOT NULL THEN 'stale' ELSE 'ok' END;"
)"
if [[ "${SCHEMA_STATE//[[:space:]]/}" == "stale" ]]; then
  cat >&2 <<EOF
The local database '$DB_NAME' still has Django's default auth_user table and no identity_user table.
The custom user model cannot migrate on top of that schema.
Recreate this database, or run RESET_CONFIRM=yes infrastructure/scripts/reset-local.sh to delete the local Compose volume.
See docs/LOCAL_SETUP.md.
EOF
  exit 1
fi

export DJANGO_SETTINGS_MODULE="${DJANGO_SETTINGS_MODULE:-config.settings_local}"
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
"$ROOT/infrastructure/scripts/ensure-object-storage.sh"

echo "PostgreSQL and private object storage are ready. Start the API and web processes separately:"
echo "  apps/api/.venv/bin/python apps/api/manage.py runserver 8000"
echo "  cd apps/web && npm run dev"

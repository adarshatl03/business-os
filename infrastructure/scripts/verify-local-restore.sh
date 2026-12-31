#!/usr/bin/env bash
# Dump the local synthetic database, restore it into a throwaway database, compare counts, then drop the throwaway.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

SOURCE_URL="${MIGRATION_DATABASE_URL:-${DATABASE_URL:?'Set DATABASE_URL before verifying restore.'}}"
RESTORE_DB="${RESTORE_DB:-businessos_restore_verify}"
COMPOSE_DB="${COMPOSE_DB:-businessos-db}"

if [[ "$RESTORE_DB" == "businessos" || "$RESTORE_DB" == "postgres" ]]; then
  echo "Refusing to restore over the source database name." >&2
  exit 1
fi

python_bin="${ROOT}/apps/api/.venv/bin/python"
if [[ ! -x "$python_bin" ]]; then
  python_bin="python3"
fi

eval "$(
  "$python_bin" - "$SOURCE_URL" <<'PY'
import shlex
import sys
from urllib.parse import urlparse, unquote

parsed = urlparse(sys.argv[1])
print(f"PGUSER={shlex.quote(unquote(parsed.username or ''))}")
print(f"SOURCE_DB={shlex.quote((parsed.path or '/').lstrip('/'))}")
PY
)"

docker_psql() {
  infrastructure/scripts/docker.sh exec -e "PGUSER=${PGUSER}" "$COMPOSE_DB" \
    psql -d "$1" -v ON_ERROR_STOP=1 "${@:2}"
}

cleanup() {
  docker_psql postgres -c "DROP DATABASE IF EXISTS ${RESTORE_DB};" >/dev/null || true
}
trap cleanup EXIT

DUMP="$(mktemp)"
infrastructure/scripts/docker.sh exec -e "PGUSER=${PGUSER}" "$COMPOSE_DB" \
  pg_dump --format=custom --no-owner --no-acl "$SOURCE_DB" >"$DUMP"
checksum="$(sha256sum "$DUMP" | awk '{print $1}')"

docker_psql postgres -c "DROP DATABASE IF EXISTS ${RESTORE_DB};" >/dev/null
docker_psql postgres -c "CREATE DATABASE ${RESTORE_DB};" >/dev/null
infrastructure/scripts/docker.sh exec -i -e "PGUSER=${PGUSER}" "$COMPOSE_DB" \
  pg_restore --no-owner --no-acl --dbname="$RESTORE_DB" <"$DUMP"
rm -f "$DUMP"

count_sql="SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE';"
source_tables="$(docker_psql "$SOURCE_DB" -Atqc "$count_sql")"
restore_tables="$(docker_psql "$RESTORE_DB" -Atqc "$count_sql")"
if [[ "$source_tables" != "$restore_tables" ]]; then
  echo "Restore table count mismatch: source=${source_tables} restored=${restore_tables}" >&2
  exit 1
fi

record_sql="SELECT count(*) FROM records_entityrecord;"
source_records="$(docker_psql "$SOURCE_DB" -Atqc "$record_sql")"
restore_records="$(docker_psql "$RESTORE_DB" -Atqc "$record_sql")"
if [[ "$source_records" != "$restore_records" ]]; then
  echo "Restore record count mismatch: source=${source_records} restored=${restore_records}" >&2
  exit 1
fi

echo "Local restore verification passed."
echo "sourceDatabase=${SOURCE_DB}"
echo "restoreDatabase=${RESTORE_DB}"
echo "dumpSha256=${checksum}"
echo "publicTables=${restore_tables}"
echo "entityRecords=${restore_records}"

#!/usr/bin/env bash
# DESTRUCTIVE: deletes the local PostgreSQL Docker volume and all local data in it.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

cat <<'EOF'
WARNING: This command is destructive.
It stops the local BusinessOS Compose project and deletes the
businessos_postgres_data and businessos_object_storage_data volumes.
All local PostgreSQL data and emulator objects are removed.
It does not touch remote, staging or production databases.
EOF

if [[ "${RESET_CONFIRM:-}" != "yes" ]]; then
  echo "Re-run with RESET_CONFIRM=yes to proceed." >&2
  exit 1
fi

"$ROOT/infrastructure/scripts/compose.sh" down --volumes
echo "Local Compose volumes removed. Run infrastructure/scripts/start-local.sh to recreate."

#!/usr/bin/env bash
# Build the web app, start isolated e2e servers, and run Playwright Chromium tests.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$ROOT"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

"$ROOT/infrastructure/scripts/prepare-e2e-db.sh"
"$ROOT/infrastructure/scripts/ensure-object-storage.sh"

E2E_DATABASE_URL="$(
  apps/api/.venv/bin/python - <<'PY'
from urllib.parse import urlparse, urlunparse
import os
parsed = urlparse(os.environ["DATABASE_URL"])
print(urlunparse(parsed._replace(path="/businessos_e2e")))
PY
)"

export DATABASE_URL="$E2E_DATABASE_URL"
export DJANGO_SECRET_KEY="${DJANGO_SECRET_KEY:?'Set DJANGO_SECRET_KEY before running e2e.'}"
export DJANGO_ALLOWED_HOSTS="${DJANGO_ALLOWED_HOSTS:-localhost,127.0.0.1}"
export DJANGO_SETTINGS_MODULE=config.settings_local
# shellcheck disable=SC1091
source "$ROOT/infrastructure/scripts/ensure-mfa-key.sh"

WEB_PORT="${E2E_WEB_PORT:-3010}"
API_PORT="${E2E_API_PORT:-8010}"
WEB_URL="http://127.0.0.1:${WEB_PORT}"
API_URL="http://127.0.0.1:${API_PORT}/api/v1/health"

wait_http() {
  local url="$1"
  local attempts="${2:-40}"
  local i
  for i in $(seq 1 "$attempts"); do
    if curl -fsS --connect-timeout 1 --max-time 2 "$url" >/dev/null 2>&1; then
      return 0
    fi
    sleep 0.25
  done
  echo "Timed out waiting for $url" >&2
  return 1
}

port_in_use() {
  curl -fsS --connect-timeout 1 --max-time 2 "$1" >/dev/null 2>&1
}

if port_in_use "$WEB_URL" || port_in_use "$API_URL"; then
  echo "E2E ports ${WEB_PORT} or ${API_PORT} are already serving HTTP. Stop that process first." >&2
  exit 1
fi

(cd "$ROOT/apps/web" && npm run build)

if [[ ! -d tests/e2e/node_modules ]]; then
  (cd tests/e2e && npm ci)
fi

API_PID=""
WEB_PID=""
cleanup() {
  if [[ -n "${WEB_PID}" ]]; then
    kill -- "-${WEB_PID}" 2>/dev/null || kill "$WEB_PID" 2>/dev/null || true
  fi
  if [[ -n "${API_PID}" ]]; then
    kill -- "-${API_PID}" 2>/dev/null || kill "$API_PID" 2>/dev/null || true
  fi
  wait "$WEB_PID" 2>/dev/null || true
  wait "$API_PID" 2>/dev/null || true
}
trap cleanup EXIT

setsid "$ROOT/apps/api/.venv/bin/python" "$ROOT/apps/api/manage.py" runserver "127.0.0.1:${API_PORT}" --noreload \
  >/tmp/businessos-e2e-api.log 2>&1 &
API_PID=$!

(
  cd "$ROOT/apps/web"
  export API_PROXY_TARGET="http://127.0.0.1:${API_PORT}"
  exec setsid npx next start --port "$WEB_PORT" --hostname 127.0.0.1
) >/tmp/businessos-e2e-web.log 2>&1 &
WEB_PID=$!

wait_http "$API_URL"
wait_http "$WEB_URL"

export E2E_REUSE_SERVERS=1
(cd tests/e2e && npx playwright test)

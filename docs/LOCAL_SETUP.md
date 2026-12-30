# Local setup, tests and troubleshooting

**Trace:** E04-13. These commands were written for the current engineering baseline. Re-run them after checkout; do not assume they pass on another machine until repeated.

Pinned runtimes: Python 3.14.4, Node 24.24.0, npm 11.21.3, PostgreSQL 16.6 in Compose.

## 1. Prerequisites

- Linux or WSL with `python3`, `node`, `npm` and `curl`
- Docker Compose. If the WSL `docker` CLI is missing, the scripts use Docker Desktop's Windows engine
- Copy `.env.example` to `.env`. Do not commit `.env`

Local PostgreSQL is published on host port **54329** because Windows PostgreSQL often occupies 5432.

## 2. First-time setup

```bash
cp .env.example .env
infrastructure/scripts/start-local.sh
python3 -m venv apps/api/.venv
apps/api/.venv/bin/pip install -r apps/api/requirements-dev.txt
npm ci --prefix apps/web
npm ci --prefix tests/e2e
npx --prefix tests/e2e playwright install chromium
```

`start-local.sh` starts Compose, waits for database health, creates the API virtualenv if needed, migrates and runs the synthetic seed.

Start the processes in separate terminals:

```bash
set -a && source .env && set +a
apps/api/.venv/bin/python apps/api/manage.py runserver 8000
```

```bash
cd apps/web && npm run dev
```

The API health probe is `GET http://127.0.0.1:8000/api/v1/health`. Readiness is `GET http://127.0.0.1:8000/api/v1/ready`.

## 3. Migrations and seed

```bash
set -a && source .env && set +a
apps/api/.venv/bin/python apps/api/manage.py migrate
apps/api/.venv/bin/python apps/api/manage.py seed_synthetic
apps/api/.venv/bin/python apps/api/manage.py showmigrations
```

`seed_synthetic` writes only the local bootstrap marker. It does not load customer records.

The custom user model (`identity.User`) cannot be applied on top of a database that already created Django's default `auth_user` table. Recreate that local or isolated e2e database before migrating. Destructive reset of the local Compose volume requires `RESET_CONFIRM=yes infrastructure/scripts/reset-local.sh`.

## 4. Test commands

```bash
infrastructure/scripts/check.sh
infrastructure/scripts/scan.sh
infrastructure/scripts/e2e.sh
```

- `check.sh` runs Ruff, Pytest against PostgreSQL, web lint/format/typecheck/Vitest and the OpenAPI drift check. Web typecheck runs `next typegen` first so a clean tree does not depend on a previous `.next` directory
- `scan.sh` rejects committed env files, scans tracked files for private keys and runs `npm audit`
- `e2e.sh` prepares isolated database `businessos_e2e`, builds the web app, starts ports 8010 and 3010, then runs Chromium tests

Refresh the committed API contract after serializer or route changes:

```bash
set -a && source .env && set +a
cd apps/api && DJANGO_SETTINGS_MODULE=config.settings_test .venv/bin/python manage.py export_openapi
```

## 5. Destructive local reset

```bash
RESET_CONFIRM=yes infrastructure/scripts/reset-local.sh
```

This deletes the local `businessos_postgres_data` volume. It does not touch remote databases. The command exits 1 without `RESET_CONFIRM=yes`.

## 6. Troubleshooting

| Symptom | What to check |
|---|---|
| `docker: command not found` in WSL | Start Docker Desktop and keep the Windows engine available, or enable WSL integration |
| PostgreSQL authentication failure on port 5432 | Use `DATABASE_URL` with host port 54329 from `.env.example` |
| `ImproperlyConfigured` from test settings | Export a `postgres://` `DATABASE_URL`. SQLite is bootstrap-only |
| `Set DJANGO_SECRET_KEY` | Copy `.env.example` to `.env` or export the variable |
| Playwright waits several minutes on WSL | Use `infrastructure/scripts/e2e.sh`. Closed localhost ports can time out instead of refusing connections |
| Ports 3010 or 8010 already serving HTTP | Stop the leftover e2e process, then re-run `e2e.sh` |
| OpenAPI drift | Run `manage.py export_openapi` and include the updated `contracts/openapi.v1.json` |
| Migrate fails after the custom user model | The existing database still has Django `auth_user`. Recreate the local or e2e database, then migrate |
| `next dev` reports another instance | Use the existing process or stop it. E2E uses `next start` on port 3010 |

SQLite may appear only when `DATABASE_URL` is unset. Integration tests, seed, readiness and e2e require PostgreSQL.

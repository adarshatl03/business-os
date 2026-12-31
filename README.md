# BusinessOS — Dynamic Business Workflow Builder

**Status:** engineering baseline in progress • **Working name:** BusinessOS (not a finalized brand) • **Baseline:** 2026-12-30 • **License:** proprietary

A metadata-driven, multi-tenant platform that lets businesses configure applications, data, forms, views, rules and approvals. The first commercial offering is an assisted purchase request and approval solution for small businesses. The platform is reusable; the purchase process is a versioned configuration package, not a custom backend.

## Start here

| File | Purpose |
|---|---|
| [AGENTS.md](AGENTS.md) | Instructions for Codex and other coding agents |
| [TODO.md](TODO.md) | Authoritative delivery checklist: 30 epics, 101 stories, 363 tasks |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Contribution and safety rules |
| [LICENSE](LICENSE) | Proprietary license |
| [Master plan](docs/MASTER_PLAN.md) | Original product strategy, risk register and roadmap |
| [PRD](docs/PRD.md) | Pilot scope, personas, requirements and acceptance criteria |
| [System design](docs/SYSTEM_DESIGN.md) | Boundaries, metadata, runtime, async jobs, and the 50-gap design trace |
| [Database design](docs/DATABASE_DESIGN.md) | Relational/JSONB model, invariants, RLS, locks and migrations |
| [API specification](docs/API_SPECIFICATION.md) | Proposed v1 endpoints, versioning, errors, pagination, concurrency and idempotency |
| [Security](docs/SECURITY.md) | Threat model, abuse cases, authorization precedence and production controls |
| [Test plan](docs/TEST_PLAN.md) | Fixtures, all 55 baseline verification scenarios and release evidence |
| [Deployment](docs/DEPLOYMENT.md) | Environments, CI/CD, backup/restore, monitoring and operations |
| [ADR index](docs/adr/README.md) | Accepted architecture decisions and alternatives |
| [FormixUI audit](docs/FORMIXUI_AUDIT.md) | License/compatibility record and vendored source decision |
| [Local setup](docs/LOCAL_SETUP.md) | Setup, migrations, tests and troubleshooting |
| [MFA](docs/MFA.md) | Privileged MFA enrollment, recovery and reset procedure |
| [Tenant offboarding](docs/TENANT_OFFBOARDING.md) | Metadata export and persisted deletion requests exist; record/file export and purge remain later work; close does not delete rows |
| [Founder blockers](docs/FOUNDER_BLOCKERS.md) | Checklist of founder-side decisions, access and historical answers |
| [Chat gap review](docs/CHAT_GAP_REVIEW.md) | Gaps between the ChatGPT plan and this implementation chat |

## Current repository layout

```text
business-os/
├── README.md
├── AGENTS.md
├── TODO.md
├── CONTRIBUTING.md
├── LICENSE
├── .env.example
├── docs/
├── contracts/         # Generated OpenAPI for implemented routes
├── apps/web/          # Next.js + TypeScript + Tailwind
├── apps/api/          # Django + DRF
├── packages/
├── templates/
├── infrastructure/    # Compose and local start/reset scripts
├── tests/e2e/
└── .github/workflows/
```

This is not a working purchase workflow. Signup, verification, session login, password reset, MFA and identity screens exist. Authenticated users can create an organization; the server provisions the default workspace and owner membership. Organization screens cover listing, switching, invitations, members, role assignment, owner transfer, close/reopen and settings. Suspended or closing organizations stay readable and reject writes. Current tenancy tables have forced RLS. The API connects as `businessos_app` and sets transaction-local tenant context after membership checks. Migrations and seed still use the owner database role. Metadata runtime and approvals are not implemented yet. ADR-001 through ADR-011 are accepted. Form controls use copied FormixUI source under `apps/web/src/vendor/formix-ui`. The published `formix-ui` package is not a dependency. See [docs/FORMIXUI_AUDIT.md](docs/FORMIXUI_AUDIT.md). The remote is `git@github.com:adarshatl03/business-os.git`. The repository is public. Ruleset `protect-develop-main` protects `develop` and `main` and requires status check `checks`.

## Verified local commands

These commands were run on Linux WSL with Python 3.14.4, Node 24.24.0 and npm 11.21.3. Re-run them after checkout; do not assume they pass on another machine until repeated.

Copy `.env.example` to `.env` for local values. Replace `IDENTITY_MFA_FERNET_KEY` with a generated Fernet key before starting the API. Do not commit `.env`.

PostgreSQL:

```bash
infrastructure/scripts/start-local.sh
```

`start-local.sh` starts Compose, waits for health, migrates and runs the synthetic seed. Docker Desktop WSL integration for Ubuntu provides the native Linux `docker` CLI. If that CLI cannot reach the socket, the scripts fall back to Docker Desktop's Windows engine.

API:

```bash
python3 -m venv apps/api/.venv
apps/api/.venv/bin/pip install -r apps/api/requirements-dev.txt
export DJANGO_SECRET_KEY='replace-with-a-long-local-only-secret'
export DJANGO_DEBUG=true
export DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
export IDENTITY_MFA_FERNET_KEY="$(apps/api/.venv/bin/python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())")"
export DATABASE_URL='postgres://businessos:businessos@127.0.0.1:54329/businessos'
export DJANGO_SETTINGS_MODULE=config.settings_local
apps/api/.venv/bin/python apps/api/manage.py check
apps/api/.venv/bin/ruff check apps/api
apps/api/.venv/bin/ruff format --check apps/api
cd apps/api && DJANGO_SETTINGS_MODULE=config.settings_test .venv/bin/pytest
```

Web:

```bash
cd apps/web
npm ci
npm run lint
npm run format:check
npm run typecheck
npm run test
npm run build
npm run dev
```

Full local quality gate:

```bash
infrastructure/scripts/check.sh
```

`check.sh` also regenerates OpenAPI and fails if `contracts/openapi.v1.json` drifted. Refresh the committed contract with:

```bash
cd apps/api && .venv/bin/python manage.py export_openapi
```

Dependency and secret scan:

```bash
infrastructure/scripts/scan.sh
```

Playwright:

```bash
infrastructure/scripts/e2e.sh
```

`e2e.sh` creates the isolated `businessos_e2e` database from `DATABASE_URL`, builds the web app, starts the API on port 8010 and the web app on port 3010, then runs Chromium tests, including two-tenant organization isolation. After the 2026-12-31 authorized reset, the documented default `businessos` database also migrates and the same local checks pass.

GitHub Actions workflow `.github/workflows/ci.yml` runs the same checks on `develop`, `main` and pull requests with `contents: read` permissions. It uses ephemeral PostgreSQL, CI-only placeholder credentials and no deploy secrets. `config.settings_test` refuses SQLite. Automated API tests require PostgreSQL. Playwright uses `config.settings_local` and derives a throwaway MFA key when `CI=true` and `IDENTITY_MFA_FERNET_KEY` is unset.

Destructive local reset:

```bash
RESET_CONFIRM=yes infrastructure/scripts/reset-local.sh
```

That command deletes the local `businessos_postgres_data` volume. It does not touch remote databases.

SQLite remains bootstrap-only when `DATABASE_URL` is unset. Integration tests and seed require PostgreSQL. GitHub Actions pins `ubuntu-24.04` so Python 3.14.4 can install. [CI #6](https://github.com/adarshatl03/business-os/actions/runs/52930575671) passed on `develop` at `6394bf6`. See [docs/LOCAL_SETUP.md](docs/LOCAL_SETUP.md) for setup, migrations, tests and troubleshooting.

## Delivery strategy

1. Validate one buyer and paid pilot scope (E01–E02). Keep customer interviews and pricing assumptions separate from evidence.
2. Architecture decisions ADR-001 through ADR-011 are accepted. E04 local setup, contracts and CI foundation are in place. Complete remaining E06 isolation evidence before E07.
3. Build a synthetic vertical slice: two tenants → dynamic entity → published form/grid → generic purchase approval → audit history.
4. Complete all applicable real-data safety gates, including authorization, tested restore, privacy review, entitlement handling and support readiness.
5. Onboard one paid pilot; stabilize and measure adoption before adding more templates or visual builders.

## Source of truth and review

The master plan retains the long-term intent; PRD defines the proposed enabled scope; the SDD, data/API/security contracts refine engineering behavior; ADRs record accepted decisions; TODO tracks work. If they conflict, stop the affected implementation, record a decision, align the documents and only then proceed. An unchecked task is not evidence of completion. An accepted ADR must not weaken a release safety gate.

The documents assume a solo founder, approximately 12 hours/week, no initial spend for discovery/prototype, and Indian SMEs as the first market. Actual customer demand, costs, commercial terms, legal obligations and implementation estimates remain unverified. No employer code, customer records or confidential artifacts may be reused without authorization.

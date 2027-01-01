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
| [Migration recovery](docs/MIGRATION_RECOVERY.md) | Failed migration recovery, irreversible transforms and local restore verification |
| [Tenant offboarding](docs/TENANT_OFFBOARDING.md) | Metadata export and persisted deletion requests exist; record/file export and purge remain later work; close does not delete rows |
| [Founder blockers](docs/FOUNDER_BLOCKERS.md) | Checklist of founder-side decisions, access and historical answers |
| [Chat gap review](docs/CHAT_GAP_REVIEW.md) | Gaps between the ChatGPT plan and this implementation chat |
| [Query benchmark](docs/QUERY_BENCHMARK.md) | Local synthetic query mix, load and p95 evidence |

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

This is not a working purchase workflow. Signup, verification, session login, password reset, MFA and identity screens exist. Authenticated users can create an organization; the server provisions the default workspace, owner membership, and seeded system roles. Assigned-role grants resolve with most-specific scope and deny-overrides. Current organization admin, record, upload, attachment-link and download routes authorize through the central policy service; remaining workflow routes must use the same service. Organization screens cover listing, switching, invitations, members, role assignment, owner transfer, close/reopen and settings. Owners can assign or revoke seeded policy roles with confirmation and an effective-access summary; members cannot see that panel. Suspended or closing organizations stay readable and reject writes. Current tenancy, policy, support-grant, audit, application, entity, form, record and file metadata tables have forced RLS. `files_storedfile` stores tenant, uploader, classification, size, checksum, status, scan status and retention. `files_recordattachment` links a ready file to a same-tenant record attachment field. Local and CI use a private SeaweedFS S3-compatible emulator with separate `businessos-local` and `businessos-ci` buckets; anonymous object reads are denied. Employees with `record.create` can initiate a private upload with `POST /api/v1/organizations/{organizationId}/files/uploads`. Initiation validates declared size, extension and MIME type, generates an `org/{orgId}/files/{fileId}` object key, enforces organization and pending-upload quotas, and returns a short-lived PUT URL. The uploader finalizes with `POST /api/v1/organizations/{organizationId}/files/{fileId}/finalize`. Finalize verifies object existence, size and PDF/PNG/JPEG bytes, stores a SHA-256 checksum, and rejects size or content mismatches. The file is then quarantined and scanned. A clean scan marks it ready. An infected scan rejects it. Scanner failure keeps it quarantined. Local and CI use a signature scanner. Employees with `record.update` can link a ready file they uploaded to a writable attachment field with `POST /api/v1/organizations/{organizationId}/records/{recordId}/attachments` and unlink with `DELETE .../attachments/{attachmentId}`. Linking requires CSRF, `expectedRecordVersion` or `If-Match`, field write, a same-tenant ready file, and the field type/size/count limits. `GET .../attachments` lists readable attachments without download URLs. Soft-deleted records cannot be linked. `GET /api/v1/organizations/{organizationId}/files/{fileId}` returns authorized metadata without object keys. `POST .../files/{fileId}/download` requires `record.read` and CSRF and returns a signed GET URL on the object-storage origin that expires after 60 seconds by default. Downloads use allowlisted PDF/PNG/JPEG content types and `Content-Disposition: attachment`. Issued download URLs remain valid until expiry after access is revoked. `manage.py cleanup_files` deletes expired pending, rejected and unattached files plus orphan objects, then organization file quota counts only non-deleted rows. Lifecycle tests cover foreign and guessed file IDs, anonymous object denial, oversize initiation, infected content, scan failure, expired signed URLs and cleanup. The production storage provider and a dedicated production scanner remain founder decisions. Form upload components remain E14-08. Form drafts and immutable form versions store format-version-1 layouts that reference stable field IDs; field type and validation stay on the entity. The web field registry renders every pilot field type with loading, error, disabled and read-only states. Studio preview uses those adapters for synthetic samples and read-only live records. Studio also runs a React Hook Form/Zod synthetic form check that maps visible backend field errors and conflict codes, and never writes live records. Builders with `application.configure` can list, create, read and PATCH draft forms. The entity editor form designer places fields into sections, groups and columns, edits form name, modes and layout properties, previews synthetic sample values from the current draft layout, and stacks columns on narrow screens. Publish freezes form versions. An entity can keep multiple draft forms. The first form create binds empty create, edit and view actions to that form. Builders with `application.configure` can GET/PATCH `/applications/{applicationId}/entities/{entityId}/form-selection`. Selected draft and published runtime is `GET .../forms/runtime?mode=`. Publish freezes `formSelections` into the application manifest; later draft selection edits do not rewrite that snapshot. View-specific form bindings can be saved in draft and fail validation with `FORM_VIEW_MISSING` until E15 views exist. Builders can preview create, edit and view modes from the draft runtime. Published form runtime intersects the snapshot with record and field permissions, returns server-provided create defaults and omits hidden fields. Mode preview evaluates `visibleWhen`, `requiredWhen`, `readOnlyWhen` and cross-field `constraint` rules against current values; rules that reference unreadable fields fail closed. The form designer warns before discarding unsaved layout or selection edits. Runtime forms lock submit while a request is in flight, reuse the same create `Idempotency-Key` on an identical retry, and block another save after `RECORD_VERSION_CONFLICT` until the record is reloaded. Form tests cover rendering, invalid metadata, keyboard submit, stacked columns, error display and raw API bypasses; disabled UI is not authorization. Generic published record pages remain later E15 work. Application drafts, immutable published versions and draft navigation rows are stored. Builders with `application.configure` can create, list, read and update draft name, description and icon, and can manage draft navigation items, order and entity/view UUID references; owner administration does not grant that access. The same builders can attach, list, rename and detach draft entities, and navigation items require an active entity on that application. Detach archives the entity and is blocked while a navigation item still references it. Published application versions store an immutable format-version-1 manifest; draft edits do not rewrite that snapshot. Entity, entity-version and field metadata tables exist with tenant RLS. Text-family fields validate length, trim, email, URL, phone and optional bounded patterns. Field validation rules can require, lock, constrain, hide or default values from typed conditions. Condition-hidden stored values are retained; writes that change those hidden values are rejected. Create skips defaults and required checks for currently hidden fields. Numeric fields validate integer, decimal, currency and percentage precision, scale and range. Date fields keep date-only values, wall-clock times and UTC datetimes distinct; tenant timezone is used only for datetime display. Choice fields store stable option UUIDs; labels are display-only. Renaming or archiving an option keeps stored record UUIDs. New writes reject archived option IDs. Boolean fields accept JSON booleans only. User lookups require active organization members. Record lookups require an active target entity on the same application. System fields for IDs, audit metadata, auto-number and workflow status are read-only and reject client defaults. Field defaults are checked against the type-specific schema. Builders can list, create, update, reorder, deprecate and archive draft fields and choice options. Field aliases and types stay immutable after create. Label changes do not rewrite stored record values or published snapshots. Field aliases stay unique per entity after archive, option labels stay reserved, and archived IDs remain readable. Field order is stored as `sort_order`. Studio screens cover applications, application setup, draft navigation, configuration preview, validate/publish/lifecycle, version history, attached entities and the entity editor. Stored field lists remain storage metadata; form layout is edited separately on the same page. The field editor includes a reusable condition editor for field rules and rejects invalid conditions before the draft is saved. Condition evaluation caps depth, nodes, `in` lists and evaluation steps, and visibility/default rules cannot form recursive field cycles. Nested, null, boundary and malformed conditions are covered by Hypothesis and seeded TypeScript property tests. Builders can create attachment fields with file or image kind, allowed PDF/PNG/JPEG types, and max file count/size limits. Record attachment linking is implemented; form upload components remain E14-08. Record JSONB writes still reject attachment values. `records.EntityRecord` stores tenant-scoped JSONB payloads pinned to an entity schema version, with record version, audit timestamps and soft-delete metadata. Record payloads are keyed by immutable field IDs; missing keys, JSON null, empty strings and empty lists stay distinct, and decimal values stay canonical strings. `records.validation.validate_record_write` is the authoritative backend validator for unknown, disallowed and invalid field values. Employees with `record.create`/`record.read`/`record.update` can create, list, read, patch and soft-delete records at `/api/v1/organizations/{organizationId}/entities/{entityId}/records` and `/records/{recordId}`. Create applies configured defaults. PATCH merges `changes` and `unsetFieldIds` with the stored record. Updates and deletes require `expectedRecordVersion` or `If-Match`; stale writes return 409 `RECORD_VERSION_CONFLICT`. Responses include `ETag: "record-<version>"`. The server assigns record ID, audit and auto-number system fields and rejects client writes to those fields. Currency and decimal values persist as canonical strings; JSON numbers are rejected. `entities.numeric_fields.calculate_decimal` performs Decimal add/subtract/multiply and revalidates field scale. `policy.record_scope.apply_record_scope` filters record querysets before list bounds and before get/update/delete. Seeded `own` matches records created by the actor, `assigned` currently matches none until workflow tasks exist, and `all` requires an explicit grant. Team/department record scope is not a pilot default. Record responses omit unreadable fields. Writes require field `write`; hidden field IDs are omitted from error payloads. Field create seeds employee write, manager read and auditor read. Record lookup writes persist same-tenant `record_links` and reject wrong-entity or foreign targets. Referenced records cannot be deleted while active links remain, lookup cycles are rejected, and reads mark missing lookup targets. Unique field writes reserve canonical values in `records_recorduniquevalue`; duplicates return 409 `UNIQUE_CONFLICT`. Missing, null and optional blank text skip reservation, and soft delete releases the reservation. Auto-number create locks a tenant sequence, writes the formatted value, and never reuses committed numbers. Record create requires `Idempotency-Key`; the same key and payload replay the authorized record, and a different payload returns 409 `IDEMPOTENCY_KEY_REUSED`. Create, update and delete append `records_recordrevision` snapshots. `GET /records/{recordId}/history` returns masked history and stays available after soft delete. `GET /entities/{entityId}/records/deleted` lists scoped recycle-bin records. `POST /records/{recordId}/restore` requires `record.delete` and revalidates uniqueness and lookup targets; occupied unique values return 409 `UNIQUE_CONFLICT`. Soft-deleted rows stay until restore or later tenant offboarding. The v1 query compiler validates typed filters, searches readable searchable text fields, and applies tenant/record/field policy before results and counts. Owner-scoped saved filters revalidate the current schema and grant no extra record access. Active own-scope listing has a tenant/entity/creator index, and fields marked `indexed` receive type-matched JSONB expression indexes. Query execution caps depth, nodes, page size, statement time and per-actor rate. Local 10,000-row query p95 is recorded in `docs/QUERY_BENCHMARK.md`. Authorized query is `POST /api/v1/organizations/{organizationId}/entities/{entityId}/records/query`. Record and user lookup search are `GET .../entities/{entityId}/lookups` and `GET .../lookups/users`. Both accept `search`, `pageSize` and a signed `cursor`, and return `nextCursor`. Form lookup selectors search those authorized endpoints, store UUID values, and render `Unavailable lookup` for missing or stale targets. Draft mode preview stays isolated and does not fetch live lookups. Saved-filter HTTP APIs are not implemented yet. Import parsing accepts UTF-8 CSV and first-sheet XLSX within documented size, row and column caps, maps headers to stable field IDs, and canonicalizes dates, organization-timezone datetimes and decimal strings. Employees with `record.create` can upload a CSV or XLSX preview at `POST /api/v1/organizations/{organizationId}/entities/{entityId}/imports`. Preview stores parsed headers and rows, suggests or accepts a mapping to writable field IDs, and never creates records. `GET`/`PATCH /api/v1/organizations/{organizationId}/imports/{importId}` read or complete that actor-owned mapping. Complete mappings validate each row through the record create defaults, field-write checks and `validate_record_write`, and report spreadsheet row errors plus unique duplicate candidates. Preview still creates no records. Preview declares create-only writes, rejected unique collisions, all-or-nothing commit and required commit `Idempotency-Key`. Employees with `record.create` can commit a valid preview with `POST /api/v1/organizations/{organizationId}/imports/{importId}/commit` and `Idempotency-Key`. Commit stores a durable `records_importjob`, processes bounded batches with tenant context on every batch, and reports progress at `GET /api/v1/organizations/{organizationId}/import-jobs/{jobId}`. `POST .../import-jobs/{jobId}/cancel` stops queued or running jobs. Failed or cancelled jobs compensate created records so partial imports are not left live. `GET /api/v1/organizations/{organizationId}/imports/{importId}/errors` downloads a CSV error report whose formula-like cells are neutralized. Condition documents reuse the v1 expression AST through `expressions.condition_ast` and `contracts/condition-ast.v1.json`. Evaluation keeps missing/null comparisons false, compares datetimes as UTC instants, uses Decimal for money, and treats multi-select equality as ordered. Backend condition validation rejects hidden or unknown field references without naming those IDs. Authorized evaluation masks unreadable payload fields and rejects script expressions. The TypeScript preview uses the same condition fixtures; the backend remains authoritative. Owner administration and configuration-only builder roles do not grant record access. Builders with `application.configure` can validate a draft with `POST /api/v1/organizations/{organizationId}/applications/{applicationId}/validate`. Validation reports entity, field, rule, permission, lookup and navigation issues without publishing. Navigation view IDs remain invalid until E15 views exist. The same builders can list published versions with `GET /api/v1/organizations/{organizationId}/applications/{applicationId}/versions` and preview a draft with `GET /api/v1/organizations/{organizationId}/applications/{applicationId}/preview`. Builders with `application.publish` can publish with `POST /api/v1/organizations/{organizationId}/applications/{applicationId}/publish` and `expectedDraftRevision`. Publish freezes entity schemas, form versions and an immutable application manifest. Invalid drafts cannot publish. Retrying the same draft revision returns the existing version. Draft edits after publish do not rewrite that snapshot. Builders with `application.publish` can unpublish, republish, roll back or archive with `POST /api/v1/organizations/{organizationId}/applications/{applicationId}/unpublish`, `/republish`, `/rollback` and `/archive`. Unpublish and archive keep the published version and historical records readable. Unpublished and archived applications reject record writes. Republish restores the preserved version only when the draft revision is unchanged; later draft edits must be published as a new version. Rollback republishes a compatible older snapshot without rewriting records. The application Studio page lets builders edit setup and navigation, inspect a draft preview, validate, publish and review version history. Preview defaults to synthetic sample values and never writes live records. Explicit live preview requires `record.read`, stays read-only and field-masked, and is denied for configuration-only builders. Builders can `GET /api/v1/organizations/{organizationId}/applications/{applicationId}/preview`. Builders with `application.publish` can roll back to a compatible older snapshot with `POST /api/v1/organizations/{organizationId}/applications/{applicationId}/rollback`. Rollback restores entity schema pointers, form version pointers and the published version; it does not rewrite stored records or published snapshots. Incompatible live records return 400. Builders with `application.configure` can classify draft schema changes against the published snapshot with `GET /api/v1/organizations/{organizationId}/applications/{applicationId}/schema-changes`. The report uses `compatible`, `migration_required` or `blocked`. Label and display edits, optional field adds, option add/rename/archive and unused field archive are compatible. Type, precision, required, unique, validation, relationship and new required fields need a migration. Archive of a still-referenced field is blocked. The same builders can `POST .../applications/{applicationId}/migrations/preview` with `expectedDraftRevision` to dry-run live records against the draft schema. The report includes impacted and invalid row counts, aggregated issues and suggested backfill, and omits record IDs and stored values. `POST .../migrations/{previewId}/approve` records explicit approval without publishing or rewriting records. Builders with `application.publish` can `POST .../migrations/{previewId}/execute`. Execution locks the application, entities and live records, re-scans, rebuilds unique reservations and publishes in one transaction. Direct publish of incompatible drafts returns 409 `MIGRATION_REQUIRED`. Invalid rows leave the previous published version in place. Successful execution pins live records to the newly published schema. Builders with `application.configure` can `GET .../migrations/recovery` to verify the published pointer, schema pins and unique reservations without record IDs. The same builders can `GET .../migrations/history` and `GET .../migrations/history/{runId}` to review execute actor, progress, failures and reconciliation counts. Compatible rollback is refused after irreversible unique enforcement. Local restore verification is `infrastructure/scripts/verify-local-restore.sh`. See [MIGRATION_RECOVERY.md](docs/MIGRATION_RECOVERY.md). Records keep `schemaVersionId`. Compatible publish leaves that pointer unchanged until the next successful write. `GET /api/v1/organizations/{organizationId}/entities/{entityId}/schema` returns the current published snapshot for `record.read` or `application.configure`; `schemaVersionId` selects a pinned historical snapshot. Reads keep archived field values and overlay current labels where IDs still exist. Query items include the stored schema version. The same builders can scan a field with `GET /api/v1/organizations/{organizationId}/applications/{applicationId}/entities/{entityId}/fields/{fieldId}/dependencies`. The report lists rule, permission, lookup-link, saved-filter and form references by field ID. Views, workflows and templates stay empty until those metadata types exist. Lookup-link and saved-filter entries omit live record IDs and saved-filter names. Form entries return form IDs and aliases. DELETE archive returns 409 `DEPENDENCY_EXISTS` when rules, lookup links, saved filters or forms still reference the field. Default permission rows do not block archive. The Studio entity editor shows the dependency report and disables Archive while references remain. Runtime manifest APIs are not implemented yet. Operators can read the member directory only with an owner-approved, time-limited support grant; the operator session is not impersonated as a member. The API connects as `businessos_app` and sets transaction-local tenant context after membership checks. Migrations and seed still use the owner database role. Metadata runtime and approvals are not implemented yet. ADR-001 through ADR-011 are accepted. Form controls use copied FormixUI source under `apps/web/src/vendor/formix-ui`. The published `formix-ui` package is not a dependency. See [docs/FORMIXUI_AUDIT.md](docs/FORMIXUI_AUDIT.md). The remote is `git@github.com:adarshatl03/business-os.git`. The repository is public. Ruleset `protect-develop-main` protects `develop` and `main` and requires status check `checks`.

## Verified local commands

These commands were run on Linux WSL with Python 3.14.4, Node 24.24.0 and npm 11.21.3. Re-run them after checkout; do not assume they pass on another machine until repeated.

Copy `.env.example` to `.env` for local values. Replace `IDENTITY_MFA_FERNET_KEY` with a generated Fernet key before starting the API. Do not commit `.env`.

PostgreSQL:

```bash
infrastructure/scripts/start-local.sh
```

`start-local.sh` starts Compose, waits for health, migrates, grants the runtime database role and runs the synthetic seed. Docker Desktop WSL integration for Ubuntu provides the native Linux `docker` CLI. If that CLI cannot reach the socket, the scripts fall back to Docker Desktop's Windows engine.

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

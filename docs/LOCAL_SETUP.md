# Local setup, tests and troubleshooting

**Trace:** E04-13. These commands were written for the current engineering baseline. Re-run them after checkout; do not assume they pass on another machine until repeated.

Pinned runtimes: Python 3.14.4, Node 24.24.0, npm 11.21.3, PostgreSQL 16.6 in Compose, SeaweedFS 4.56 as the local/CI S3-compatible emulator.

## 1. Prerequisites

- Linux or WSL with `python3`, `node`, `npm` and `curl`
- Docker Compose. Enable Docker Desktop WSL integration for the Ubuntu distro so `/usr/bin/docker` works. If the Linux CLI cannot reach the socket, the scripts fall back to Docker Desktop's Windows engine
- Copy `.env.example` to `.env`. Replace `IDENTITY_MFA_FERNET_KEY` with a generated Fernet key. Do not commit `.env`

Local PostgreSQL is published on host port **54329** because Windows PostgreSQL often occupies 5432.

## 2. First-time setup

```bash
cp .env.example .env
python3 -m venv apps/api/.venv
apps/api/.venv/bin/pip install -r apps/api/requirements-dev.txt
# Dev extras include pytest, ruff, Hypothesis 6.179.0 and sortedcontainers 2.4.0.
apps/api/.venv/bin/python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
# Put the generated value in .env as IDENTITY_MFA_FERNET_KEY. The example placeholder is not a valid key.
infrastructure/scripts/start-local.sh
npm ci --prefix apps/web
npm ci --prefix tests/e2e
npx --prefix tests/e2e playwright install chromium
```

`start-local.sh` starts Compose, waits for database and object-storage health, creates the API virtualenv if needed, migrates, grants the runtime database role, runs the synthetic seed and creates the private `businessos-local` bucket. Local, staging and production settings reject a missing or invalid Fernet key before migrate. If the target database still has Django `auth_user` and no `identity_user`, `start-local.sh` exits 1 before migrate and tells you to recreate that database or run the authorized volume reset.

Start the processes in separate terminals:

```bash
set -a && source .env && set +a
apps/api/.venv/bin/python apps/api/manage.py runserver 8000
```

```bash
cd apps/web && npm run dev
```

The API health probe is `GET http://127.0.0.1:8000/api/v1/health`. Readiness is `GET http://127.0.0.1:8000/api/v1/ready`. The Next.js app proxies `/api/v1` at request time to `API_PROXY_TARGET` (default `http://127.0.0.1:8000`) so browser identity calls stay same-origin. Browser identity calls need a CSRF token from `GET /api/v1/auth/csrf`. Password recovery is `POST /api/v1/auth/password/forgot` and `POST /api/v1/auth/password/reset`. Identity screens are `/sign-up`, `/verify-email`, `/sign-in`, `/mfa`, `/forgot-password`, `/reset-password` and `/account`. Privileged MFA enrollment and recovery are described in [MFA.md](MFA.md). Local and e2e processes need `IDENTITY_MFA_FERNET_KEY` so TOTP secrets can be encrypted at rest. Enrollment and confirm cannot disable an already enabled authenticator or rotate its recovery codes. Django `/admin/` requires an MFA-verified staff session and does not expose tenant or account rows. Unenrolled privileged sessions can enroll MFA on `/account`; organization, invitation and operator routes stay closed until enrollment is confirmed. Organization creation is `POST /api/v1/organizations`.

## 3. Migrations and seed

```bash
set -a && source .env && set +a
apps/api/.venv/bin/python apps/api/manage.py migrate
apps/api/.venv/bin/python apps/api/manage.py seed_synthetic
apps/api/.venv/bin/python apps/api/manage.py showmigrations
```

`seed_synthetic` writes only the local bootstrap marker. It does not load customer records. Apply `tenancy` migrations with the rest of the schema. Authenticated `GET/POST /api/v1/organizations` lists or creates tenants. Owners invite members with `POST /api/v1/organizations/{organizationId}/invitations` and list pending invitations with `GET /api/v1/organizations/{organizationId}/invitations`. Owners revoke a membership with `DELETE /api/v1/organizations/{organizationId}/members/{membershipId}`; the last owner cannot be removed. Switch the active tenant with `POST /api/v1/organizations/{organizationId}/switch`. Owners transfer ownership with `POST /api/v1/organizations/{organizationId}/transfer-owner` after password reauthentication. Owners close or reopen with `POST /api/v1/organizations/{organizationId}/close` and `/reopen`. Owners can export current tenant metadata and granted masked records, schema versions, file metadata and attachments with `POST /api/v1/organizations/{organizationId}/export` after password reauthentication. Owner administration alone does not include records. After close and a successful metadata export, owners can persist a deletion request with `POST /api/v1/organizations/{organizationId}/deletion-requests`. Staff operators can suspend, unsuspend or mark deleted with `POST /api/v1/operator/organizations/{organizationId}/suspend`, `/unsuspend` and `/mark-deleted` after password reauthentication. Mark-deleted requires a pending deletion request and does not remove rows. Operators request support with `POST /api/v1/operator/organizations/{organizationId}/support-grants` after MFA reauthentication. Owners approve or revoke with `POST /api/v1/organizations/{organizationId}/support-grants/{grantId}/approve` and `/revoke`. `GET /api/v1/operator/organizations/{organizationId}/support-view` returns the member directory only while an approved grant is unexpired and does not change the operator session into a tenant membership. Owners can list seeded roles with `GET /api/v1/organizations/{organizationId}/roles` and assign or revoke them with `POST /api/v1/organizations/{organizationId}/members/{membershipId}/roles` and `DELETE /api/v1/organizations/{organizationId}/members/{membershipId}/roles/{roleKey}`. Builders with `application.configure` can list or create applications with `GET/POST /api/v1/organizations/{organizationId}/applications` and read or update draft name, description and icon with `GET/PATCH /api/v1/organizations/{organizationId}/applications/{applicationId}`. Draft validation is `POST /api/v1/organizations/{organizationId}/applications/{applicationId}/validate` and does not publish. Publication is `POST /api/v1/organizations/{organizationId}/applications/{applicationId}/publish` with `expectedDraftRevision` and requires `application.publish`. Version history is `GET /api/v1/organizations/{organizationId}/applications/{applicationId}/versions` and requires `application.configure`. Draft preview is `GET /api/v1/organizations/{organizationId}/applications/{applicationId}/preview`. Default `mode=synthetic` uses sample values. `mode=live` requires `record.read` and is read-only. Lifecycle routes are `POST .../unpublish`, `.../republish`, `.../rollback` and `.../archive` with the same grant and revision. Rollback also requires `versionId` and restores a compatible older snapshot without rewriting records. Unpublish and archive keep historical records readable and reject new record writes. Apply `applications` migrations so `source_draft_revision` exists on published versions. Draft menu items use `GET/POST .../applications/{applicationId}/navigation`, `PATCH/DELETE .../navigation/{itemId}` and `POST .../navigation/reorder`. Suspended, closing and deleted states block writes; these routes do not delete organization rows. Record/file export and purge orchestration is designed in [TENANT_OFFBOARDING.md](TENANT_OFFBOARDING.md). RLS is enabled on current tenancy, policy, audit, application, entity, record and file metadata tables. Apply `files` migrations so `files_storedfile` and `files_recordattachment` exist. Those tables store metadata only until an upload is initiated. Upload initiation is `POST /api/v1/organizations/{organizationId}/files/uploads` and requires `record.create`, CSRF and a write-capable organization. The server validates declared filename, MIME type and size, generates the object key, and returns a short-lived PUT URL. The uploader finalizes with `POST /api/v1/organizations/{organizationId}/files/{fileId}/finalize`. Finalize verifies the stored object size and bytes, rejects mismatches, then quarantines and scans the file. Local and CI default `MALWARE_SCANNER=signature`. A clean scan marks the file ready. Scan failure leaves it quarantined. Local and CI object storage is the SeaweedFS emulator on `127.0.0.1:8333`. Local uses bucket `businessos-local`; CI uses `businessos-ci`. `ensure-object-storage.sh` creates the environment bucket and verifies anonymous reads fail. Staging and production must set dedicated `OBJECT_STORAGE_*` values and cannot use the emulator endpoint, local bucket names or placeholder credentials. Production storage provider, region and credentials remain founder decisions. `manage.py migrate` and `seed_synthetic` use the owner `DATABASE_URL`. `runserver` and Pytest use `businessos_app` with `DATABASE_APP_PASSWORD`. Each request sets transaction-local `app.user_id` and, after membership validation, `app.tenant_id`. Organization screens are `/organizations`, `/organizations/{organizationId}` and `/invitations/accept`. Owners manage seeded policy roles from the Policy roles panel on the organization page. Builders manage application drafts at `/organizations/{organizationId}/applications`. The application page at `/organizations/{organizationId}/applications/{applicationId}` covers setup, navigation, synthetic draft preview, optional read-only live preview, validate/publish/lifecycle, compatible rollback, version history and attached entities. Stored fields are edited at `/organizations/{organizationId}/applications/{applicationId}/entities/{entityId}`. Draft forms are `GET/POST .../entities/{entityId}/forms`. Form selection is `GET/PATCH .../entities/{entityId}/form-selection`. The entity editor form designer edits draft form name, modes and layout properties, warns before discarding unsaved edits, and previews synthetic sample values without writing live records. Runtime forms lock submit while a request is in flight. Form tests cover keyboard submit, stacked columns, error display and raw hidden/read-only write denials. Apply `entities` migrations so `draft_form_selection` exists. Field APIs are `GET/POST /api/v1/organizations/{organizationId}/applications/{applicationId}/entities/{entityId}/fields` and the nested field, reorder, option, deprecate and archive routes. Alias and type cannot change after create. Label changes do not rewrite stored values. Choice option rename or archive keeps stored option UUIDs. Attachment fields accept `kind` `file` or `image`, file-service PDF/PNG/JPEG `allowedTypes`, `maxFiles` 1–20 and `maxFileBytes` up to `MAX_UPLOAD_BYTES`. Record attachments are `GET/POST /api/v1/organizations/{organizationId}/records/{recordId}/attachments` and `DELETE .../attachments/{attachmentId}`. Link and unlink require `record.update`, CSRF and `expectedRecordVersion` or `If-Match`. Only ready files uploaded by the actor can attach. Soft-deleted records return 404. File metadata is `GET /api/v1/organizations/{organizationId}/files/{fileId}`. Authorized download is `POST .../files/{fileId}/download` and returns a signed URL on the object-storage origin that expires after `DOWNLOAD_URL_TTL_SECONDS` (default 60). The response uses allowlisted content types and `Content-Disposition: attachment`. Expired pending, rejected and unattached files are cleaned with `DJANGO_USE_OWNER_DB=1 apps/api/.venv/bin/python apps/api/manage.py cleanup_files`. Pending uploads default to 24 hours. Unattached ready files and rejected files default to 7 days. Attached files stay until unlink. Soft-deleted records keep their attachments until later record purge. Field dependency scans are `GET .../fields/{fieldId}/dependencies` for builders with `application.configure`. Archive of a referenced field returns 409 `DEPENDENCY_EXISTS`. Schema-change classification is `GET /api/v1/organizations/{organizationId}/applications/{applicationId}/schema-changes` and requires `application.configure`. The report classes draft changes as `compatible`, `migration_required` or `blocked` against the published snapshot. Dry-run is `POST /api/v1/organizations/{organizationId}/applications/{applicationId}/migrations/preview`. Approval is `POST .../migrations/{previewId}/approve`. Execution is `POST .../migrations/{previewId}/execute` and requires `application.publish`. Direct publish of incompatible drafts returns 409 `MIGRATION_REQUIRED`. Published entity schema is `GET /api/v1/organizations/{organizationId}/entities/{entityId}/schema` for `record.read` or `application.configure`. Optional `schemaVersionId` returns a pinned historical snapshot. Compatible publish leaves record `schemaVersionId` unchanged until the next successful write. Recovery verification is `GET .../migrations/recovery`. Migration history is `GET .../migrations/history` and `GET .../migrations/history/{runId}`. Local dump/restore verification is `infrastructure/scripts/verify-local-restore.sh`. See [MIGRATION_RECOVERY.md](MIGRATION_RECOVERY.md). Apply `applications` migrations so `applications_schemamigrationpreview` and `applications_schemamigrationrun` exist. Owner administration does not grant `application.configure`. Record write validation is `records.validation.validate_record_write`. Record routes are `GET/POST /api/v1/organizations/{organizationId}/entities/{entityId}/records` and `GET/PATCH/DELETE /api/v1/organizations/{organizationId}/records/{recordId}`. Create applies defaults. PATCH uses `changes` and optional `unsetFieldIds`. Updates and deletes require `expectedRecordVersion` or `If-Match: "record-<version>"`. Currency values persist as canonical decimal strings. Record list, get, update and delete apply `own`/`assigned`/`all` scopes before the list bound. Record responses omit unreadable fields, and writes require field `write`. Record lookup writes persist same-tenant `record_links`. Record DELETE restricts referenced targets, lookup cycles are rejected, and responses include lookup `missing` flags. Unique field writes reserve canonical values and return 409 `UNIQUE_CONFLICT` on duplicates. Soft delete releases those reservations. Auto-number fields receive server-assigned `prefix`/`pad` values from `records_recordsequence`; committed numbers are never reused. Record create requires `Idempotency-Key`. Same key and payload replay the authorized record; a different payload returns 409 `IDEMPOTENCY_KEY_REUSED`. Owner administration does not grant record access. History is `GET /api/v1/organizations/{organizationId}/records/{recordId}/history`. Recycle bin is `GET /api/v1/organizations/{organizationId}/entities/{entityId}/records/deleted`. Restore is `POST /api/v1/organizations/{organizationId}/records/{recordId}/restore` with `expectedRecordVersion` or `If-Match`. Restore revalidates unique values and lookup targets. Soft-deleted rows are retained; there is no record purge route. Query filters use the v1 AST in `contracts/query-ast.v1.json` and request validation in `contracts/query-request.v1.json`. `records.query_compile` compiles those requests to ORM filters. Authorized query is `POST /api/v1/organizations/{organizationId}/entities/{entityId}/records/query`. Authorized record export is `POST /api/v1/organizations/{organizationId}/entities/{entityId}/records/export` and requires explicit `record.export` plus `record.read`. It stores an actor-owned artifact and returns 202. Download is `GET /api/v1/organizations/{organizationId}/exports/{exportId}/download` and regenerates capped CSV under current grants. Expired artifacts are removed with `DJANGO_USE_OWNER_DB=1 apps/api/.venv/bin/python apps/api/manage.py cleanup_exports`. Lookup search is `GET .../entities/{entityId}/lookups` and `GET .../lookups/users`. Saved filters persist in `records_savedfilter`. Apply `records` migrations so `records_recordlink`, `records_recorduniquevalue`, `records_recordsequence`, `records_idempotencyreceipt`, `records_recordrevision`, `records_savedfilter`, `records_importpreview`, `records_importjob` and `records_exportartifact` exist before using lookup, unique, auto-number, create-retry, history, restore, saved filters, spreadsheet import or record export. Queued import jobs can be recovered with `DJANGO_USE_OWNER_DB=1 apps/api/.venv/bin/python apps/api/manage.py process_import_jobs`. Those migrations also create `records_own_active_idx`, `pg_trgm` and `records_sync_field_query_indexes` for fields marked `indexed`. Local query timings: `DJANGO_USE_OWNER_DB=1 DJANGO_SETTINGS_MODULE=config.settings_local apps/api/.venv/bin/python apps/api/manage.py benchmark_queries`. See [QUERY_BENCHMARK.md](QUERY_BENCHMARK.md).

The custom user model (`identity.User`) cannot be applied on top of a database that already created Django's default `auth_user` table. Recreate that local or isolated e2e database before migrating. Destructive reset of the local Compose volume requires `RESET_CONFIRM=yes infrastructure/scripts/reset-local.sh`.

## 4. Test commands

```bash
infrastructure/scripts/check.sh
infrastructure/scripts/scan.sh
infrastructure/scripts/e2e.sh
```

- `check.sh` starts the private object-storage emulator, then runs Ruff, Pytest against PostgreSQL, web lint/format/typecheck/Vitest and the OpenAPI drift check. Web typecheck runs `next typegen` first so a clean tree does not depend on a previous `.next` directory
- `scan.sh` rejects committed env files, scans tracked files for private keys and runs `npm audit`
- `e2e.sh` prepares isolated database `businessos_e2e`, builds the web app, starts ports 8010 and 3010, then runs Chromium tests. Local e2e requires `IDENTITY_MFA_FERNET_KEY`. GitHub Actions sets `CI=true` and derives a throwaway key from `DJANGO_SECRET_KEY` when the Fernet key is unset

Refresh the committed API contract after serializer or route changes:

```bash
set -a && source .env && set +a
cd apps/api && DJANGO_SETTINGS_MODULE=config.settings_test .venv/bin/python manage.py export_openapi
```

## 5. Destructive local reset

```bash
RESET_CONFIRM=yes infrastructure/scripts/reset-local.sh
```

This deletes the local `businessos_postgres_data` and `businessos_object_storage_data` volumes. It does not touch remote databases. The command exits 1 without `RESET_CONFIRM=yes`. After a reset, run `infrastructure/scripts/start-local.sh` to recreate Compose, migrate and seed. That path was rechecked on 2026-12-31 after the founder ran the authorized reset.

## 6. Troubleshooting

| Symptom | What to check |
|---|---|
| `docker: command not found` in WSL | Start Docker Desktop and enable Settings → Resources → WSL Integration → Ubuntu. Open a new WSL terminal after enabling it |
| `permission denied` on `/var/run/docker.sock` | Open a new WSL login shell so the `docker` group membership is loaded |
| PostgreSQL authentication failure on port 5432 | Use `DATABASE_URL` with host port 54329 from `.env.example` |
| Object storage is not reachable | Run `infrastructure/scripts/ensure-object-storage.sh` and confirm `127.0.0.1:8333` answers |
| `ImproperlyConfigured` from test settings | Export a `postgres://` `DATABASE_URL`. SQLite is bootstrap-only |
| `Set DJANGO_SECRET_KEY` | Copy `.env.example` to `.env` or export the variable |
| `IDENTITY_MFA_FERNET_KEY must be set` | Generate a Fernet key and put it in `.env`. See `.env.example` |
| `IDENTITY_MFA_FERNET_KEY is not a valid Fernet key` | Replace the `.env.example` placeholder with a generated Fernet key |
| `CSRF_TRUSTED_ORIGINS must be set` | Staging and production must list the browser origins, for example `https://app.example.test` |
| Browser blocks scripts after a CSP change | Local and e2e Next responses currently allow `'unsafe-inline'` scripts and styles. Confirm the page is served by this app, then check the response `Content-Security-Policy` header |
| Playwright waits several minutes on WSL | Use `infrastructure/scripts/e2e.sh`. Closed localhost ports can time out instead of refusing connections |
| Ports 3010 or 8010 already serving HTTP | Stop the leftover e2e process, then re-run `e2e.sh` |
| OpenAPI drift | Run `manage.py export_openapi` and include the updated `contracts/openapi.v1.json` |
| Lost MFA authenticator and recovery codes | After out-of-band identity checks, run `python manage.py disable_mfa --email USER --confirm-email USER` from `apps/api`. See [MFA.md](MFA.md) |
| Migrate fails after the custom user model | The existing database still has Django `auth_user`. `start-local.sh` exits 1 for that schema. Recreate the local or e2e database, then migrate. Volume reset still requires `RESET_CONFIRM=yes` |
| `next dev` reports another instance | Use the existing process or stop it. E2E uses `next start` on port 3010 |

SQLite may appear only when `DATABASE_URL` is unset. Integration tests, seed, readiness and e2e require PostgreSQL.

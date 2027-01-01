# Deployment, CI/CD and Operations — BusinessOS

**Status:** proposed runbook; no infrastructure provisioned, deployment performed or restore measured. **Trace:** E04, E19–E26. Initial development may use free resources; production requires funded, reliable infrastructure and independent backups. Provider, region, runtime versions and credentials are open decisions. No executable deployment files are included.

## 1. Environments and topology

| Environment | Purpose | Data / access |
|---|---|---|
| Local | Development and synthetic seed | Local fake data; developer-only credentials |
| CI | Repeatable automated verification | Ephemeral DB, fake providers, isolated credentials |
| Staging | Release candidate, migration/restore drill | Synthetic or explicitly approved sanitized data; separate secrets |
| Production | Authorized paid pilot | Actual customer data only after safe-pilot gate; restricted operator access |

Proposed initial production topology: TLS reverse proxy → Next.js web and Django API on private network → PostgreSQL; separate worker for durable events; private object storage and off-server encrypted backups. Redis/Celery optional until needed, not a substitute for durable event store. Keep DB and queue off public internet. Dedicated staging credentials/bucket/database; do not clone live data into development. Consider managed DB/backup when operational capacity or reliability requires it; no vendor or free-tier availability assumed.

## 2. Configuration and secret inventory

Names are proposed except where `.env.example` and settings already implement them. Example values are placeholders only. Local and CI object storage uses the SeaweedFS emulator. Staging and production must supply dedicated `OBJECT_STORAGE_*` values; the production provider remains an open founder decision.

| Variable / group | Purpose | Secret? |
|---|---|---|
| `APP_ENV`, `APP_BASE_URL`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` | Environment, gateway and origin config. Staging and production refuse to start without `CSRF_TRUSTED_ORIGINS` because the browser origin is the web app while the API sees the proxied host. | No |
| `DJANGO_SECRET_KEY` | Session/CSRF signing | Yes |
| `DATABASE_URL` | Restricted runtime DB credentials | Yes |
| `IDENTITY_MFA_FERNET_KEY` | Encrypt TOTP secrets at rest | Yes |
| `MIGRATION_DATABASE_URL` | Separate migration role; deploy job only | Yes |
| `OBJECT_STORAGE_ENDPOINT`, `OBJECT_STORAGE_BUCKET` | Private object config | No |
| `OBJECT_STORAGE_ACCESS_KEY`, `OBJECT_STORAGE_SECRET_KEY` | Narrow storage permissions | Yes |
| `EMAIL_PROVIDER_KEY`, `EMAIL_FROM` | Transactional notifications | Key yes |
| `REDIS_URL` | Queue/cache if adopted | Yes if includes credentials |
| `BILLING_ENABLED`, `BILLING_WEBHOOK_SECRET` | Optional gateway; off by default | Secret yes |
| `ERROR_TRACKING_DSN`, `LOG_LEVEL` | Observability | Treat provider token as secret |
| `MAX_UPLOAD_BYTES`, `MAX_PAGE_SIZE`, `JOB_RETRY_LIMIT` | Resource limits | No |
| `MALWARE_SCANNER` | Local/CI signature scanner; staging/production dedicated scanner | No |
| `BACKUP_DESTINATION`, backup encryption key/identity | Off-server recovery | Credentials/key yes |

Secrets never in source, logs, client bundle or build artifacts. Inject at runtime or secret store. Use least privilege, documented rotation, environment-specific identities, separate backup/migration role, CI deploy restrictions and audit. Validate required settings on startup; production debug off. Never publish actual `.env`.

## 3. Local setup requirements (E04)

- [ ] Detect actual OS, shell and runtimes; pin supported compatible Node, Python, PostgreSQL and package manager versions.
- [ ] Initialize monorepo, lockfiles, Docker Compose (web/API/DB, optional worker/storage emulator), `.env.example`, migrations and synthetic seed command.
- [ ] Provide verified README commands for dependency installation, dev start/stop, lint/typecheck, unit/integration/E2E, seed/reset test data and migration status.
- [ ] Ensure destructive reset commands explicitly target local/CI only and require guard; no production credentials in dev environment.
- [ ] Smoke test clean setup and CI on fresh environment. Record actual output.

No commands are advertised as working before the repository exists.

## 4. CI and release pipeline

```mermaid
flowchart LR
    P[PR] --> L[Lint / typecheck / scans]
    L --> T[Unit + PostgreSQL integration]
    T --> E[Essential E2E / contract]
    E --> B[Versioned build artifacts]
    B --> S[Deploy staging]
    S --> M[Migration / smoke / security / restore checks]
    M --> A{Authorized release approval}
    A -->|Go| R[Production rollout]
    A -->|No-go| F[Fix and retest]
    R --> H[Health checks / observe / rollback decision]
```

CI must run against actual lockfiles, pin action versions as appropriate, scan secrets/dependencies/licenses, verify tenant/RLS tests with real runtime role, preserve redacted outputs. Build immutable artifacts tagged by commit/release; deploy same reviewed artifact to staging then production. Never commit keys into images or expose them to untrusted PR runs. Production deployment requires explicit authorization and recorded sign-off; no automatic deployment merely because tests pass. GitHub Actions Playwright uses `config.settings_local`. When `CI=true` and `IDENTITY_MFA_FERNET_KEY` is unset, the e2e scripts derive a throwaway Fernet key from `DJANGO_SECRET_KEY`. Staging and production must set a real key. The reverse proxy must overwrite `X-Forwarded-Proto`; staging and production trust that header for HTTPS redirects and Secure cookies.

## 5. Release runbook

### Preflight

- [ ] Identify version/commit, enabled scope, open defects, maintenance window and customer notice if needed.
- [ ] Review migrations for expand/contract compatibility, lock duration and rollback implications; test staging with representative volume and active workflows.
- [ ] Verify recent encrypted backup, object manifest and actual restore evidence; record recovery point. Confirm enough disk/DB capacity and valid credentials.
- [ ] Verify auth/MFA, tenant isolation, private files, entitlement/expiry, monitoring, incident contacts and support readiness. Complete gates F/G as applicable.

### Rollout

1. Stop or drain incompatible jobs if required; apply controlled maintenance/read-only mode for incompatible schema changes. Preserve outbox and checkpoints.
2. Run reviewed migrations using separate authorized migration role; check actual results before switching traffic. Never auto-apply destructive changes without review.
3. Deploy reviewed API/web/worker artifacts; ensure versions can coexist during rollout. Start workers only when schema/handler compatible.
4. Verify health/readiness, authenticated synthetic smoke workflow, tenant-negative test, queue processing and error/latency metrics. Do not use customer records for destructive smoke checks.
5. Record release outcome, artifact version, migration state and monitoring window; reopen writes only after verification.

### Rollback / recovery

If release fails, stop rollout, preserve logs, disable impacted writes/jobs, assess whether previous app artifact is compatible with current schema. Roll back binaries only when compatible. For irreversible data change, use reviewed restore/reconciliation, account for writes since backup and customer impact; do not blindly reverse migrations or restore over live data. Verify isolation, links, schemas, workflows, attachments and job dedupe before reopening. Record incident and regression tests.

## 6. Backup and recovery procedure

Target RPO ≤24h and RTO ≤4h, not measured. Schedule at least daily encrypted database backups plus object/version manifests; consider PITR and shorter intervals based on measured loss tolerance. Store separately from primary server with restricted restore credentials, checksums, retention/expiry policy and alerts for failure/age. Protect key recovery separately; never rely on same disk/VM snapshot only. Record schema version, backup timestamp, object manifest and restore prerequisites. Do not back up secrets into unprotected archives.

Restore drill:

1. Choose an authorized backup and isolated environment; disable outbound notifications, billing and external jobs. Record incident start/recovery point.
2. Verify checksums and decrypt via approved access. Restore DB and matching object manifest; use compatible application/migration version.
3. Reconcile entity/version/record counts, composite FK integrity, unique reservations, active workflow/task history and attachment hashes. Run two-tenant negative tests and verify restricted DB role.
4. Reconcile outbox/idempotency/provider state and deletion tombstones; do not send historical external effects or resurrect purged tenants.
5. Measure RPO (failure time minus recovered consistent point) and RTO (recovery initiation to verified usable service); attach actual evidence. Document failures and corrective actions.

Repeat before real-data launch, after major storage/schema changes and periodically according to approved schedule. Verify backup deletion/expiry aligns with retention and closure policy. Local synthetic dump/restore verification is `infrastructure/scripts/verify-local-restore.sh` and [MIGRATION_RECOVERY.md](MIGRATION_RECOVERY.md). That local check does not measure production RPO/RTO or replace the isolated restore drill.

## 7. Monitoring and alerting

| Signal | Proposed alert / response |
|---|---|
| Availability/health | Consecutive failures; inspect gateway/API/DB dependencies |
| API error rate and p95 | Compare to tested baseline; investigate sudden regression |
| DB capacity/connections/locks | Warn before exhaustion; inspect queries, storage and migration locks |
| Queue age/failed jobs | Oldest pending age above agreed SLA; retry/reconcile or disable handler |
| Backup age/failure | Missing valid backup within RPO objective; investigate immediately |
| File scan and storage | Quarantine backlog, scan errors, capacity; fail closed |
| Auth/authorization anomalies | Unusual attempts/denials; security triage and scoped containment |
| Billing reconciliation | Manual/provider discrepancy, duplicate events; pause affected automation |
| Spend and quotas | Budget threshold and projected growth; cap nonessential use |

Set actual thresholds after load tests and pilot expectations. Metrics/logs must not expose secrets, record values or personal identifiers; correlation IDs and bounded tenant-safe labels. Establish operator contact, escalation and response expectations appropriate for solo founder (do not promise 24/7 support without capacity).

## 8. Operator actions and support

Tenant suspension: authorized reason, revoke/deny business writes and queued user work according to policy, preserve export/owner recovery path where contract allows. Support access: MFA, explicit scope/reason/expiry and audit, no blanket impersonation. Failed job: inspect safe error, validate tenant and current permissions, retry only replay-safe action; reconcile ambiguous external outcome. Billing: use audited manual change until verified gateway integration; preserve records on expiry/downgrade, read/export policy from PRD. Offboarding: approved request, export, cancel sessions/jobs, purge and reconcile with documented backup expiry. Incident: follow [SECURITY](SECURITY.md) containment and notification procedure.

## 9. Budget and readiness

Original budget hypothesis ₹900–₹6,700/month for initial production compute/database/storage/email/domain/backups/monitoring; no verified quotes or provider commitment. Include tax, bandwidth, backups, malware scanning, support time and paid recovery/hosting in actual cost model. Validate before onboarding; set billing alerts and spending limits. Free prototype hosting is not a production guarantee.

- [ ] Provider/region, capacity and backup funding approved.
- [ ] Actual local/CI/staging commands and deployment files tested.
- [ ] Runtime/migration/backup roles, secret rotation and private network verified.
- [ ] Restore, incident and rollback drill evidence attached.
- [ ] Security/privacy/customer agreement and enabled-scope UAT passed.
- [ ] Operator/support and budget owner assigned; release authorized.

# Verification and Test Plan — BusinessOS

**Status:** planned, unexecuted. **Trace:** E25 and all epic acceptance criteria. This document preserves all 55 verification cases from [TODO](../TODO.md) and adds a reproducible fixture/load/evidence strategy. No tests have been run, no pass rate exists.

## 1. Scope and approach

Test enabled functionality against the [PRD](PRD.md), [system design](SYSTEM_DESIGN.md), [database contract](DATABASE_DESIGN.md), [API contract](API_SPECIFICATION.md) and [security model](SECURITY.md). Negative tests are mandatory for each access/mutation path; a passing UI-only test cannot establish backend security. Run database tests against actual PostgreSQL with restricted runtime role, not only SQLite or mocked ORM. Do not use production customer data in fixtures. Every test records reproducible seed, commit, environment, command, output and defect ID where applicable.

| Layer | Proposed tool | Coverage |
|---|---|---|
| Frontend unit/component | Vitest + appropriate DOM test library | Metadata renderers, condition fixtures, form modes, loading/error/keyboard states |
| Backend unit | Pytest | AST, validation, normalization, graph validation and transitions |
| Backend integration | Pytest + PostgreSQL + DRF test client | CRUD, transactions, RLS, tenant scope, policy, versions and jobs |
| Contract | OpenAPI validation, shared JSON fixtures | DTO/error schema, TS/Python rule semantics, decimal/date values |
| Browser E2E | Playwright | Identity → tenant → app install → generated form → approval → history |
| Property-based | Hypothesis 6.179.0 / seeded TS generator | Random schemas, bounded ASTs, valid/invalid graphs, seed replay. Condition nested/null/boundary/malformed properties live in `expressions/test_condition_properties.py` and `condition-ast.property.test.ts` |
| Security | Threat-driven tests, dependency scanning, applicable ASVS review | Isolation, injection, auth/CSRF, uploads, export, operator access |
| Performance | Load tool selected in E25, SQL query plans | Normal record APIs, grids, 100k records, concurrency and quotas |
| Recovery | Isolated staging restore/fault injection | DB/object recovery, outbox failure/retry, migrations, worker restart |
| UAT | Agreed customer script | Actual enabled process; authorized pilot users and support |

CI runs lint/type checks, unit, integration and essential E2E on changes. Full negative security suite, accessibility, load, migration and restore drills on applicable release candidates. Pin actual versions and commands in E04; do not invent passing outputs or executable scripts.

## 2. Canonical synthetic fixture

Use deterministic seed `20261230` (proposed), stable aliases mapped to UUIDs by seed scripts. Tenant A and B each install same template but receive separate IDs, memberships, field/option IDs, record IDs, attachments and workflow versions. Include equal business labels/searchable text across tenants to test collisions and leak prevention.

| Actor per tenant | Grant |
|---|---|
| Owner | Tenant admin and explicit data permissions for fixture |
| Builder | Configuration/publish only, no record data |
| Requester | Own drafts/requests; no approval |
| Manager 1 / Manager 2 | Eligible manager; test concurrent decision |
| Finance | Eligible finance task; no unrelated record access |
| Auditor | Scoped read-only and explicit export grant |
| Deactivated user | No active access; stale assigned task case |
| External user | Not a member; forbidden |
| Operator | Safe control-plane metadata only; support grant tested separately |

Seed cases: request amounts `49999.99`, `50000.00`, `50000.01`, `60000.00`; blank/invalid amount, negative quantity, invalid lookup, optional field absent/null, removed historical option, duplicate unique value, stale record version, rejected/withdrawn/approved terminal records. Create v1 workflow and v2 draft/published variant with different threshold to test pinning. Include restricted field that is present in stored data but forbidden to requester/builder. Test two separate simultaneous DB connections for race scenarios; a sequential mock is not a concurrency test. Files use harmless synthetic documents and safe scanner test fixtures, never real malware.

## 3. Vertical-slice E2E matrix

| Case | Procedure | Assertions |
|---|---|---|
| VS01 | Seed tenants and sign in as builder | Only authorized config visible; no production values |
| VS02 | Install purchase template, edit draft, validate and publish | Snapshot frozen, tenant IDs remapped; runtime manifest consistent. Partial evidence: validate reports invalid drafts without publishing; publish freezes entity schemas and an application manifest; unpublish/archive keep historical records readable and block new writes. Studio can edit setup/navigation, preview synthetic draft samples, validate, publish, list version history and roll back a compatible older snapshot. Default preview does not load live records. Explicit live preview is read-only and denied without `record.read`. Invalid drafts cannot replace a live published version. Draft-only fields stay out of live record writes until publish. Template install and runtime launch remain later work. |
| VS03 | Requester creates draft using generated form | System fields assigned; direct invalid/forbidden API input rejected |
| VS04 | Submit amount below/equal threshold and approve | Manager task once, Approved, no finance task |
| VS05 | Submit amount above threshold; manager then finance approve | Sequential tasks, exact state/audit history |
| VS06 | Request changes and resubmit; reject and create new linked draft; withdraw | Correct lifecycle and pending-task cleanup |
| VS07 | Duplicate/concurrent approval; stale record edit | One effect, conflict/replay response, no duplicate task/event |
| VS08 | Publish new workflow while original runs | Existing pinned behavior; draft isolated |
| VS09 | Disable approver and reassign | Unauthorized completion denied, audit reason |
| VS10 | Try direct foreign IDs, hidden field queries and unauthorized file/export | No disclosure or mutation |
| VS11 | Fail notification delivery after commit and restart worker | State retained, bounded retries/reconciliation |
| VS12 | Review history and verify generic engine implementation | No purchase-specific logic outside template/config |

Map VS cases to PRD VA-01–VA-12 and E21 tasks; preserve baseline T/X IDs below.

## 4. Baseline acceptance cases (preserved from TODO)

### Mandatory cases

Source §27 test cases are preserved by ID. For every test, record environment, commit, fixture/seed, actual result, pass/fail, evidence and defect ID. T25 is deferred until general automation is exposed; T29 is deferred only while payment webhook endpoints remain disabled. All other applicable cases are release gates for the enabled commercial scope. These are unexecuted test specifications.

- [ ] **T01 — Tenant A requests Tenant B record.** Setup/action: Two tenant fixtures; authenticated A fetches B by ID. Expected: Access denied. Implementation: E06/E07. Partial evidence: `tenancy/test_two_tenant_records.py` has Tenant A fetch Tenant B record, file and export IDs and receive 404. Guessed record IDs also return 404.
- [ ] **T02 — Tenant A searches Tenant B data.** Setup/action: Seed same searchable value across A/B; query A and inspect results/counts. Expected: No records returned. Implementation: E06/E12. Partial evidence: `POST .../records/query` with `search` returns only the authorized tenant and own-scope records; Tenant B rows with the same searchable value are absent from items and `total`. `tenancy/test_two_tenant_records.py` seeds the same title in both tenants and asserts Tenant A query total 1.
- [x] **T03 — Unauthorized file request.** Setup/action: Private object attached to B; attempt metadata and download as A. Expected: Access denied. Implementation: E17. Evidence: `files/test_lifecycle.py` attaches a ready Tenant B file, then Tenant A metadata and download return 404. Anonymous object reads return 403. Guessed IDs and a Tenant B file ID requested in Tenant A return 404. File and attachment metadata tables hide foreign-tenant rows. Upload, finalize and attachment routes against the other tenant return 404. `files/test_download_api.py` hides files from another employee outside record scope and after unlink. Verified: `check.sh` exit 0, Pytest 528 passed.
- [ ] **T04 — Submit hidden restricted field.** Setup/action: Raw PATCH/create sends restricted field; assert no write. Expected: Rejected. Implementation: E07/E10/E14. Partial evidence: record create with a hidden field returns 400 and omits the field ID from the error payload. The web record form maps only visible `fieldId` errors onto controls and does not name omitted IDs. Draft form layouts can place configured fields. Published form runtime omits hidden fields, labels and defaults. Form runtime also omits a field whose `visibleWhen` rule depends on an unreadable field, without naming that field. The mode preview hides condition-hidden fields and omits them from submit. Raw record writes of permission-hidden fields remain rejected. Published record grids omit unreadable columns. Record-only schema reads omit unreadable fields. Format-version-1 view metadata does not grant field access. Runtime list URL parameters are selectors only; the authorized query API remains the authority for search, filter, sort, paging and column visibility. Query `relationshipDepth` 1 omits hidden lookup fields and returns `Unavailable lookup` labels for missing or unauthorized targets without leaking names. Published view actions are intersected with current grants, and bulk delete reports per-record failures without leaking out-of-scope titles. Saved filters are owner-scoped; peer reads return 404, and stale archived or hidden field references return 400 without naming those field IDs. Runtime export actions stay hidden until `record.export` is granted, and hidden fields remain omitted from exported CSV. Draft view preview returns synthetic sample rows and does not read live records or grant field access. Runtime list tests omit hidden columns and leaked hidden values, and unknown query select IDs return 400 without record titles.
- [ ] **T05 — Concurrent duplicate unique value.** Setup/action: Two concurrent transactions create same normalized unique value. Expected: Only one succeeds. Implementation: E10. Partial evidence: two simultaneous API creates of the same unique text value return 201 and 409 `UNIQUE_CONFLICT`, and one reservation row remains.
- [ ] **T06 — Simultaneous approvals.** Setup/action: Two concurrent authorized approval requests; count state/events/tasks. Expected: One valid transition. Implementation: E16.
- [ ] **T07 — Repeated approval API request.** Setup/action: Replay identical idempotency key; compare stored effects. Expected: No duplicate effects. Implementation: E16.
- [ ] **T08 — Invalid workflow state.** Setup/action: Publish definition with unreachable or invalid state references. Expected: Publication blocked. Implementation: E16.
- [ ] **T09 — Active workflow edited.** Setup/action: Start version 1; publish version 2; complete original task. Expected: Existing instance unaffected. Implementation: E11/E16.
- [ ] **T10 — Required field omitted.** Setup/action: Omit required field in direct API; assert validation and no row. Expected: Validation error. Implementation: E10/E13. Partial evidence: record create that omits a required title returns 400 and inserts no row.
- [ ] **T11 — Field renamed.** Setup/action: Rename field label; read old record and evaluate old references. Expected: Historical data preserved. Implementation: E09/E11. Partial evidence: draft label rename keeps record payloads keyed by field ID, leaves the published snapshot label unchanged until the next publish, and rejects alias changes. After a compatible publish, GET still returns the stored value and the record keeps its previous `schemaVersionId` until the next successful write. Current schema reads overlay the new label.
- [ ] **T12 — Referenced field deleted.** Setup/action: Attempt delete/archive of field referenced by rule/form. Expected: Dependency protection applied. Implementation: E11. Partial evidence: `GET .../fields/{fieldId}/dependencies` reports rule, permission, lookup-link, saved-filter and form references. DELETE archive of a field referenced by another field rule or a form layout returns 409 `DEPENDENCY_EXISTS`. View blocking remains later work.
- [ ] **T13 — Cross-tenant lookup.** Setup/action: A links record in B; assert API rejection and DB constraint. Expected: Rejected. Implementation: E10. Partial evidence: record create rejects foreign, missing, wrong-entity and deleted lookup targets with 400, and a raw cross-tenant link insert fails the composite FK.
- [ ] **T14 — Stale record version update.** Setup/action: Update same record with old version after newer commit. Expected: Conflict response. Implementation: E10. Partial evidence: stale `expectedRecordVersion` or `If-Match` returns 409 `RECORD_VERSION_CONFLICT` and leaves the stored record unchanged; concurrent updates with the same version allow one success. Record create replay with the same `Idempotency-Key` and payload returns the original record; incompatible reuse returns 409 `IDEMPOTENCY_KEY_REUSED`. Record history re-applies current field masks and links each mutation to an audit event. Restore with a stale version also returns 409 `RECORD_VERSION_CONFLICT`. The web runtime form maps that conflict, blocks another submit until reload, and reuses the same create `Idempotency-Key` for an identical retry.
- [ ] **T15 — Invalid spreadsheet import.** Setup/action: Import mixed valid/invalid rows; inspect preview and error report. Expected: Error report generated. Implementation: E18. Partial evidence: mapped preview reports invalid rows and duplicate candidates without creating records; commit of those previews returns 400; the actor-owned CSV error report lists the invalid cells.
- [ ] **T16 — Malicious spreadsheet formula in export.** Setup/action: Export text with formula-like prefix; verify safe spreadsheet cell. Expected: Formula neutralized. Implementation: E18. Partial evidence: record CSV export artifacts prefix formula-like text cells with `'`, including `=CMD`, and keep documented numeric signs. `records/test_import_export_suite.py` also covers formula injection on download after artifact creation.
- [ ] **T17 — Notification delivery fails.** Setup/action: Force notification provider failure after transition commit; retry. Expected: Retry without duplicate transition. Implementation: E19.
- [ ] **T18 — Worker restarts during job.** Setup/action: Stop/restart worker mid-job; check recovery and duplicate effects. Expected: Recoverable execution. Implementation: E19.
- [ ] **T19 — Subscription expires.** Setup/action: Advance subscription into expiry/grace; exercise writes/read/export. Expected: Defined grace/read-only policy. Implementation: E22.
- [ ] **T20 — User permission revoked.** Setup/action: Revoke membership/role in active session; repeat protected calls. Expected: Subsequent unauthorized access blocked. Implementation: E05/E07.
- [ ] **T21 — Organization data export.** Setup/action: Export A with mixed tenant and restricted field fixtures; inspect payload. Expected: Only authorized tenant data. Implementation: E18/E24. Partial evidence: record CSV export requires `record.export` plus `record.read`, omits hidden fields, and reauthorizes download. Runtime lists hide export actions until that grant exists and still rely on the export API.
- [ ] **T22 — Backup restored.** Setup/action: Restore DB/objects into isolated environment; reconcile integrity and RPO/RTO. Expected: Verified data integrity. Implementation: E23.
- [ ] **T23 — Unpublished configuration accessed.** Setup/action: Attempt runtime access to new unpublished version and preview writes. Expected: Production access blocked. Implementation: E08/E14. Partial evidence: unpublished and archived applications reject record writes while historical record reads remain; default Studio preview uses synthetic samples rendered through the field registry, POST preview returns 405, live preview is read-only and denied without `record.read`, and preview does not change stored records. Draft form layout edits persist through configuration APIs and do not write live records. Studio form property edits and the synthetic sample preview also stay on the draft layout and do not write live records. Published form runtime uses frozen form snapshots; later draft layout edits do not change that runtime. Published selected runtime uses frozen `formSelections`; later draft selection edits do not change that runtime until republish. Compatible rollback restores the frozen selection. Create runtime is denied while the application is unpublished. Draft form runtime returns empty lookup displays. Lookup selectors search authorized paginated endpoints and keep missing values without disclosing labels. The form designer warns before discarding unsaved layout or selection edits. Form tests cover rendering, invalid metadata, keyboard submit, stacked columns, error display, CSRF and raw hidden/read-only writes after published runtime omitted or locked those fields. Runtime application and view reads use published snapshots; later draft edits and unpublished applications are not served.
- [ ] **T24 — Invalid expression.** Setup/action: Send invalid expression/type/operator/depth; assert safe rejection. Expected: Safely rejected. Implementation: E13. Partial evidence: condition validation rejects unknown operators, type mismatches, excessive depth/nodes/`in` lists and inaccessible fields with safe messages; recursive visibility/default rule cycles are rejected.
- [ ] **T25 — Recursive automation.** Setup/action: Create automation triggering itself; verify capped execution and failure log. Expected: Execution limit enforced. Implementation: E28.
- [x] **T26 — Oversized file upload.** Setup/action: Attempt upload over configured size limit; verify no usable object. Expected: Rejected. Implementation: E17. Evidence: upload initiation with a declared size above `MAX_UPLOAD_BYTES` returns 400 and creates no file row or object. `files/test_lifecycle.py` repeats that check after other files exist. Finalize rejects a stored object whose size differs from the declaration and marks the file rejected. Verified: `check.sh` exit 0, Pytest 528 passed.
- [ ] **T27 — Approved record modified.** Setup/action: PATCH approved record with configured reapproval/lock policy. Expected: Workflow policy enforced. Implementation: E16.
- [ ] **T28 — Approver deactivated.** Setup/action: Deactivate assigned approver; try completion; check exception and reassignment. Expected: Exception policy applied. Implementation: E16.
- [ ] **T29 — Duplicate payment webhook.** Setup/action: Replay signed payment webhook/event ID; verify one subscription effect. Expected: Subscription updated once. Implementation: E22.
- [ ] **T30 — Tenant quota exceeded.** Setup/action: Exceed tenant quota including parallel creates; verify bounded rejection. Expected: Controlled rejection without data loss. Implementation: E20/E22.

### Additional verification scenarios (derived from source gaps and implementation details)

- [ ] **X01 — RLS connection reuse.** Run sequential A/B requests on pooled connection; verify tenant context reset and restricted role cannot bypass RLS.
- [ ] **X02 — Builder vs production data.** Grant configuration-only access; verify schema edits are allowed but records, values, export and attachment content are denied. Partial evidence: a configuration-only builder can load synthetic preview and is denied live preview and record reads; attachment list/link and file download of live records are denied for users without `record.read`/`record.update`; a configuration-only builder is also denied record CSV export. Export artifacts reauthorize on download.
- [ ] **X03 — Indirect field disclosure.** Filter, sort, group, count or calculate with restricted field; verify policy prevents inference. Partial evidence: hidden filter, sort and select queries return 400 without naming the field ID; hidden searchable values do not match search; HTTP query pages omit hidden field IDs and values.
- [ ] **X04 — Schema migration dry run.** Introduce incompatible type/required field; validate error list and block publication until migration succeeds. Partial evidence: `GET .../schema-changes` classifies incompatible draft changes. `POST .../migrations/preview` reports invalid rows, unique collisions and suggested backfill without record IDs. Explicit approval does not publish. Direct publish of incompatible drafts returns 409 `MIGRATION_REQUIRED`. Approved execution with invalid rows leaves the previous published version in place and keeps reads on the previous published schema. Successful execution pins live records to the new schema. `applications/test_schema_evolution.py` covers failed scale conversion, new required field backfill and failed publication.
- [ ] **X05 — Migration failure/recovery.** Interrupt migration after partial work; resume or recover without publishing inconsistent schema. Partial evidence: failed execution leaves the previous published version in place. `GET .../migrations/recovery` reports the active version, schema-pin and unique consistency without record IDs. `GET .../migrations/history` records the failed attempt, actor, progress and reconciliation counts, then a later successful retry. Retry after stored rows satisfy the draft publishes a new version. Compatible rollback after unique migration returns 400. Local `verify-local-restore.sh` dumped and restored the synthetic database into a throwaway database with matching table and record counts. An injected failure after unique rebuild rolls back the published pointer and keeps schema pins consistent. Concurrent record update and migration execute serialize on the application lock. Process-kill interruption remains later work.
- [ ] **X06 — Deleted option history.** Remove dropdown option from new version; old record remains readable with historical value. Partial evidence: option rename or archive keeps the stored UUID; GET returns the historical option ID; new writes reject archived option IDs. After a compatible field archive and republish, GET still returns the archived field value and a later write retains it.
- [ ] **X07 — Recycle bin restore.** Delete a record then occupy its unique key; restore must fail safely or resolve per policy. Partial evidence: restore after the unique key is occupied returns 409 `UNIQUE_CONFLICT`, leaves the record deleted, and does not leak the conflicting value. After the occupying record is deleted, restore succeeds and re-reserves the unique value. Lookup restore fails while the target remains deleted.
- [ ] **X08 — Lookup delete/cycle.** Delete referenced target and create disallowed circular link; verify configured constraints. Partial evidence: API tests reject deleting a referenced target with 409 `DEPENDENCY_EXISTS`, reject self-links and two-node cycles, and mark missing lookup targets on read.
- [ ] **X09 — Amount boundary.** Run 49,999.99 / 50,000 / 50,000.01 INR; only last requires finance step.
- [ ] **X10 — Workflow full lifecycle.** Exercise request changes, reject/resubmit, withdraw and self-approval denial; ensure pending tasks cleaned up.
- [ ] **X11 — No approver.** Configure role without eligible members; exception queue, no silent approval.
- [ ] **X12 — Outbox crash windows.** Crash before commit and after commit before dispatch; only committed events deliver, duplicate effects controlled.
- [ ] **X13 — Date and decimal semantics.** Test UTC midnight, date-only display, tenant timezone, null and precision; no floating point drift in authoritative calculations. Partial evidence: record create stores currency `"60000.0"` as `"60000.00"`, keeps date-only `2027-01-15` unchanged under tenant timezone `Asia/Kolkata`, and canonicalizes `2027-01-15T05:30:00+05:30` to `2027-01-15T00:00:00Z`. JSON numbers and naive datetimes are rejected.
- [ ] **X14 — Session and CSRF.** Attempt revoked session, invalid CSRF and replayed password-reset token; reject.
- [ ] **X15 — Support access.** Attempt admin data read without explicit scoped grant; deny and audit appropriate events. Partial evidence: operator support-view without an approved grant returns 403 and writes `support.access.deny`. Approved unexpired grants can read the current member directory. Record support reads remain unimplemented.
- [x] **X16 — File lifecycle.** Attempt forged file ID, scan failure, expired signed link and orphan cleanup; enforce private access. Evidence: `files/test_lifecycle.py` returns 404 for a guessed file ID, rejects an EICAR PDF, keeps a failed scan quarantined, expires a 1-second signed URL, and cleanup deletes the rejected file while the attached ready file remains. Anonymous object reads return 403. `files/test_cleanup.py` removes expired unattached files and orphan keys under one tenant prefix. Verified: `check.sh` exit 0, Pytest 528 passed.
- [ ] **X17 — Offboarding.** Close test tenant; verify export authorization and purge across active storage, jobs, caches and retention policy.
- [ ] **X18 — Performance.** Record 100k-per-entity workload, tenant/concurrency mix and p95; compare to stated targets.
- [ ] **X19 — Accessibility/browser/mobile.** Verify keyboard/focus/error semantics, screen-reader labels, responsive layouts and supported browser matrix. Partial evidence: record grids wrap in a horizontal scroll region; keyboard sort, selection and view save are covered in unit tests; the published list and view designer stayed usable at 390×844. The supported browser matrix remains later work.
- [ ] **X20 — Webhook and SSRF (V1).** Verify stale/replayed signatures, private-IP destination, redirect and DNS rebinding protection; no unauthorized outbound requests.
- [ ] **X21 — Template package (V1).** Export/import configuration, remap IDs, preserve customizations and reject foreign-tenant references.
- [ ] **X22 — Automation partial execution (V1).** Fail second action after first commits; replay or compensate without duplicate irreversible side effect.
- [ ] **X23 — Backup recovery.** Compare restored DB/object manifest, schema/workflow versions, tenant authorization and actual RPO/RTO.
- [ ] **X24 — Billing downgrade.** Downgrade below existing usage, verify defined read/write limits and data preservation.
- [ ] **X25 — Logging.** Trigger validation/authentication/worker errors containing synthetic secrets; verify logs and telemetry are redacted.

---

## 5. Performance and non-functional verification

Proposed baseline: seed 10 tenants, at least one entity per tenant with 100,000 records in a representative high-volume tenant; mix indexed/unindexed fields and duplicate sort values; realistic row widths, 10–20 fields and authorized/restricted columns. Test cold/warm cache separately and report hardware, software versions, DB configuration and network placement. Initial load profile (requires founder approval): ramp 1 → 5 → 20 concurrent authenticated virtual users; 10-minute steady-state each after warmup; mix 60% grid/list, 20% record detail, 15% writes, 5% transitions. Include adversarial bounded queries and one competing import job. Report p50/p95/p99, throughput, error rate, DB CPU/IO, memory, slow queries, queue latency and per-tenant effects; repeat with recorded seed. Do not claim capacity from one benchmark.

| Objective | Measurement / proposed gate |
|---|---|
| 99.5% availability objective | Uptime monitoring after launch; report observation period; no SLA claim |
| Normal record API p95 <500 ms | Under agreed load, measure server response and error rate |
| Common grid queries p95 <1 s | Defined indexed filters and paging; report slow query classes. E12-11 local library evidence is in [QUERY_BENCHMARK.md](QUERY_BENCHMARK.md); HTTP/concurrent 100k load remains E25. |
| 100,000 records per test entity | Seed count, query plans, pagination, import/export consistency |
| 10–20 tenant initial scale objective | Multi-tenant load and per-tenant isolation |
| Responsive/accessibility | Keyboard, focus, labels, error announcements, zoom, contrast, narrow viewport; automated + manual WCAG 2.2 AA target |
| Browser support | Record tested versions of Chrome, Edge, Firefox and Safari; use actual browser coverage, do not equate WebKit with every Safari version |
| RPO 24h / RTO 4h | Timed restore into isolated environment; calculate actual loss/recovery time |
| Applicable ASVS Level 2 controls | Reviewed control-to-evidence mapping, explicit N/A justification |
| Locale/timezone/currency | UTC/date-only boundary, Indian timezone, exact decimal and translations |

## 6. Test evidence and release decision

```text
Case ID / story / task:
Commit and build artifact:
Environment / runtime / DB role / seed:
Preconditions and steps or automated command:
Expected:
Actual:
Result: PASS | FAIL | BLOCKED | NOT RUN | N/A (disabled, reason)
Output / log / screenshot reference (redacted):
Defect / owner / retest:
Reviewer and date:
```

Severity proposal: critical = tenant escape, unauthorized sensitive access, unrecoverable data loss or severe security compromise; high = integrity violation, duplicate irreversible effect, blocked core workflow, exploitable access defect; medium/low = limited impact with documented workaround. Any unresolved critical/high enabled-scope defect blocks launch. N/A only for explicitly disabled/out-of-scope functionality; T25/X20–X22 future automation and T29 automated billing may be N/A only under the relevant disabled policy. All applicable cases, restore/security checks and pilot UAT require actual evidence; no completion on planning alone.

- [ ] Review 50-gap coverage from TODO Appendix A; add regression cases for new defects.
- [ ] Attach test artifacts and observed NFR results; review failures and residual risks.
- [ ] Confirm real-data gate F and customer release gate G independently.
- [ ] Record go/no-go with owner/reviewer, enabled scope and recovery plan.

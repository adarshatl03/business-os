# Chat gap review

This file compares two sources:

1. The ChatGPT share that produced the BusinessOS plan: [Apps](https://chatgpt.com/share/6b34ef37-c970-83e8-908a-2de8ae59ba28)
2. This Cursor chat, which initialized the repo and implemented the current identity/tenancy baseline

The ChatGPT conversation ended as a documentation blueprint. It did not initialize the application, pin versions, validate customers, complete legal review, or run implementation tests. This Cursor chat closed some of those planning gaps and opened new implementation gaps.

No G01–G50 item is closed. TODO Appendix A still requires implementation evidence, reviewer and date. Partial engineering progress is recorded below and does not count as gap closure.

## 1. ChatGPT remaining gaps versus this chat

The last ChatGPT documentation package listed these remaining gaps.

| ChatGPT remaining gap | Status after this chat | Evidence / remaining work |
|---|---|---|
| Actual repository initialization | Done | `apps/web`, `apps/api`, Compose, scripts, CI workflow, proprietary license |
| Dependency version selection | Done | ADR-009; Python 3.14.4, Django 6.1.4, Next.js 16.5.3 and lockfiles |
| ADR approval | Done | ADR-001 through ADR-011 accepted. ADR-010 and ADR-011 accepted 2026-12-31 |
| FormixUI audit | Done | Founder confirmed [FORMIXUI_AUDIT.md](FORMIXUI_AUDIT.md) on 2026-12-31. E02-08 is ticked |
| Story-level effort estimates | Open | Stories still inherit epic prerequisites; no sprint estimates |
| Customer validation | Open | E01 interviews, demos, paid-pilot evidence not done |
| Legal review | Open | Employment/IP, privacy terms, permitted data classes not reviewed |
| Implementation testing | Partial | Local `check.sh` / `e2e.sh` ran for E04–E06. T01–T30 and X01–X25 remain unchecked |
| Working vertical slice | Open | No metadata entity, generated form, record submit, approval or audit history yet |
| PRD freeze | Open | [PRD.md](PRD.md) is still proposed |

## 2. ChatGPT immediate priorities versus this chat

The ChatGPT master plan said not to start with a drag-and-drop designer, CRM/ERP/HRMS, or months of unpaid feature work. The first four deliverables were:

| Priority | ChatGPT request | This chat |
|---|---|---|
| 1 | Freeze first commercial scope in a PRD | Draft exists; founder/customer review missing |
| 2 | System design, schema and security | Design docs and ADRs exist; implementation covers identity, tenancy and policy metadata |
| 3 | Convert requirements into backlog | `TODO.md` has 101 stories / 363 tasks |
| 4 | Working vertical slice: entity, form, submit, approve, audit | Not started. Current product is accounts + organizations only |

## 3. Source gaps G01–G50

Status meanings:

- **Open:** no implementation evidence
- **Partial:** some related code/tests exist, but the gap closure rule is not met
- **Deferred:** keep disabled until the later enablement gate

| Gap | Problem | Status after this chat | What is still missing |
|---|---|---|---|
| G01 | Cross-tenant data leakage | Partial | Two-tenant API, SQL join, cache, record, file, search, export and import-worker isolation tests exist. Workflow/outbox workers remain E16/E19 |
| G02 | Uncontrolled schema changes | Partial | Published entity versions and application manifests are immutable. `GET .../schema-changes` classifies draft changes. Dry-run reports invalid rows and backfill needs, approval is recorded, and execution publishes only after a clean re-scan in one transaction. Records keep `schemaVersionId`; historic reads use the pinned snapshot and current labels. Failed execution stays recoverable, recovery counts and migration history are queryable, schema-evolution tests cover rename/archive/conversion/required-field/publication/concurrency/interruption, and a local restore verification exists. Workflow-instance blocking and process-kill interruption remain open |
| G03 | Broken field dependencies | Partial | Field IDs and choice option IDs are immutable. Label and option-label changes keep stored values. `GET .../fields/{fieldId}/dependencies` scans rules, permissions, lookup links, saved filters and form layouts. Archive of a field referenced by rules, lookup links, saved filters or forms returns 409 `DEPENDENCY_EXISTS`. Views, workflows and templates remain unscanned until those metadata types exist |
| G04 | Published app changes unexpectedly | Open | No draft/publish runtime |
| G05 | Dynamic field validation bypass | Partial | Record CRUD writes call `records.validation.validate_record_write`. Field-permission write masks, imports and workflow writes are still missing |
| G06 | Concurrent record changes | Partial | `expectedRecordVersion`/`If-Match`, concurrent update tests and record-create idempotency receipts exist; workflow transition idempotency remains E16 |
| G07 | Duplicate approvals | Open | No workflow engine |
| G08 | Workflow changes during execution | Open | No workflow instances |
| G09 | Missing approvers | Open | No approver resolution |
| G10 | Unauthorized field access | Partial | Field read masks and write allowlists apply to record API, queries, imports and exports. Hidden IDs stay omitted from errors. Bulk and workflow write paths remain later |
| G11 | Invalid relationship references | Partial | Lookup writes persist same-tenant `record_links` and reject wrong-entity or foreign targets. Referenced records cannot be deleted while links remain |
| G12 | Record uniqueness race | Partial | Unique reservations, auto-number sequences and restore uniqueness conflicts have tests |
| G13 | Insecure file downloads | Partial | Authorized signed downloads, safe disposition, tenant-scoped cleanup and lifecycle tests T03/T26/X16 exist. Production scanner and storage provider remain founder decisions. |
| G14 | Sensitive data in application logs | Partial | Request IDs and some redaction exist. Restricted-field and worker-log review not done |
| G15 | No historical change tracking | Partial | Record create/update/delete/restore revisions and masked history exist; workflow history remains later |
| G16 | Backup exists but cannot restore | Open | No restore drill |
| G17 | Broken or partial imports | Partial | CSV/XLSX preview validates mapped rows through the record write path; commit jobs persist progress, cancel and compensate failed batches. Downloadable CSV error reports neutralize formula-like cells |
| G18 | Excel formula injection | Partial | Import error reports and record CSV export artifacts neutralize formula-like cells and preserve documented numeric signs. E18-11 tests cover formula injection, permission changes and cross-tenant IDs |
| G19 | Poor query performance | Open | Query engine not implemented |
| G20 | Billing event duplication | Deferred | Automated billing remains disabled |
| G21 | Expired subscriptions mishandle data | Open | Entitlements not implemented |
| G22 | Tenant deletion leaves data behind | Partial | Close/reopen and owner organization export exist. Purge is not implemented |
| G23 | Notification delivery failure | Open | Outbox/worker not implemented |
| G24 | Timezone inconsistencies | Partial | Organization timezone is stored. Record create keeps date-only values and canonicalizes offset datetimes to UTC; display formatting remains later |
| G25 | External automation loops | Deferred | General automation stays disabled |
| G26 | Webhook replay | Deferred | Webhooks stay disabled |
| G27 | Uncontrolled resource consumption | Partial | Auth/invite throttles exist. Tenant quotas are missing |
| G28 | Cross-application dependencies | Deferred | Cross-app sharing stays disabled |
| G29 | Template upgrade breaks customization | Open | No template install/upgrade |
| G30 | No configuration portability | Deferred | Package export/import is later |
| G31 | Builder modifies live customer data | Open | No builder/preview runtime |
| G32 | Cross-tenant cache leakage | Partial | Tenant cache-key helpers and reuse tests exist. Gap remains open until full cache/job evidence |
| G33 | Privileged support misuse | Partial | Owner-approved expiring grants and deny/audit exist for the current member support-view. Record support reads remain later |
| G34 | No incident response process | Open | No tabletop/runbook evidence |
| G35 | Product becomes too complicated | Open | No assisted onboarding evidence |
| G36 | Customers will not pay | Open | No paid-pilot evidence |
| G37 | Founder cannot support customers | Open | No support policy |
| G38 | Unprofitable subscription pricing | Open | Pricing is still a hypothesis |
| G39 | Employer IP conflict | Open | E02-07 not done |
| G40 | Customer privacy obligations | Open | E24 not done |
| G41 | Dependency security vulnerabilities | Partial | Local `scan.sh` exists. GitHub Actions has not run on the current tree |
| G42 | Background jobs lose tenant context | Partial | `tenant_job_scope` helper exists. No worker yet |
| G43 | Unsafe schema rollback | Open | No schema migration runtime |
| G44 | Automation changes partial data | Deferred | Automation stays disabled |
| G45 | Customer accidentally deletes records | Partial | Recycle-bin list and restore exist; recycle-bin UI remains later |
| G46 | No accessible mobile interface | Partial | Identity/org screens exist. No WCAG/mobile report |
| G47 | Lack of regional language support | Deferred | English-assisted pilot; localization later |
| G48 | Permission changes not immediately applied | Partial | Session and membership revocation exist. Role/permission cache invalidation is E07 |
| G49 | No useful default applications | Open | Purchase template not implemented |
| G50 | No product usage visibility | Open | No activation/retention report |

## 4. Acceptance tests still missing

ChatGPT required 30 mandatory cases; the backlog expanded that to 55. This chat executed local identity, organization, RLS and Playwright checks, but none of T01–T30 or X01–X25 is ticked in TODO.

Highest-priority missing tests for the current tenancy slice:

- T01 / T02 / T21 record and search isolation, blocked until records/search/export exist
- T20 full permission revocation after E07 roles
- X01 RLS connection reuse is ticked for current tenancy tables; record/file/search reuse remains open
- X14 session/CSRF is ticked from identity tests
- X17 offboarding cannot finish until export/purge exists
- X19 accessibility/mobile report is missing

## 5. Gaps this chat found that the ChatGPT plan under-specified

These were not explicit ChatGPT remaining gaps, but they now affect delivery:

- Default local database `businessos` was reset on 2026-12-31 after founder `RESET_CONFIRM=yes`. Recreating with `start-local.sh` migrated identity and tenancy tables. A leftover Django `auth_user` schema still makes `start-local.sh` exit 1 until recreate or authorized reset.
- Docker Desktop WSL integration for Ubuntu is enabled; native `/usr/bin/docker` works in a fresh WSL login shell. Scripts still fall back to the Windows engine if the Linux CLI cannot reach the socket.
- The repository is public. Ruleset `protect-develop-main` is active on `develop` and `main` and requires status check `checks`. `gh` 2.108.0 is authenticated as `adarshatl03` with admin access to this repository.
- Identity, tenancy, RLS, operator lifecycle, MFA hardening, secret-encryption, the Ubuntu 24.04 CI pin, CI evidence and extra tenancy isolation tests are on `origin/develop` at `f76d644`. Public Actions [CI](https://github.com/adarshatl03/business-os/actions/runs/52933793746) passed after pull request #2 merged.
- Repository-local Git author identity is `Adarsh A` / `adarshatl03@gmail.com`. Global Git identity remains unset.
- Runtime DB role is `businessos_app`; migrate/seed still use the owner role.
- Invitation accept needed a reviewed security-definer lookup because RLS hides invitation rows without tenant context.
- Privileged MFA currently means `is_staff` / `is_superuser` until tenant roles exist. Django `/admin/login/` previously created a session without the MFA challenge; MFA-enabled sessions now need verification. Tenant, identity user and bootstrap seed admin pages return 403, and Django Group admin is unregistered. Re-enrollment and confirm cannot disable an already enabled authenticator or rotate its recovery codes. Lost-device reset uses operator `manage.py disable_mfa` after out-of-band identity checks. Unenrolled privileged sessions can enroll MFA; organization, operator and Django admin routes stay closed until enrollment is confirmed. TOTP secrets are encrypted at rest; ADR-011 was accepted on 2026-12-31.
- Staff operators can suspend, unsuspend and mark deleted through reviewed `/api/v1/operator/organizations/{id}/suspend`, `/unsuspend` and `/mark-deleted` routes. Those routes return organization metadata only and do not grant tenant record access. Mark-deleted does not purge rows.
- E06-12 two-tenant record join, file, search and export isolation tests exist. Import, file and export workers rebind tenant context.
- E05 parent stories remain incomplete even where child tasks are ticked. US-06-02 stays open for staged purge. US-06-03 is complete.
- E06 isolation now covers record joins and record/file export. E07-01 through E07-03 policy metadata, grant resolution and the central authorization service are implemented. E07-09 and E07-10 audit events, append-only storage and authorized redacted reads exist for current organization mutations. E07-11 support grants require MFA, owner approval, reason, expiry and audit; support-view does not impersonate a member. E07-12 permission matrix covers current API surfaces and seeded roles, including application configure. Record scopes, field write masks, import mapping and query disclosure are implemented. Bulk and workflow field writes remain later. US-07-02 is complete. E08-01 metadata tables, E08-02 application list/create/detail/update routes, E08-03 draft navigation routes, E08-04 entity attach/detach routes, the E08-05 published snapshot contract, E09-01 entity identity tables, the E09-02 field metadata contract, E09-03 text-family validation, E09-04 numeric-family validation, E09-05 date-family validation and E09-06 choice/boolean option metadata, E09-07 lookup definitions, E09-08 system-field metadata and E09-10 type-specific default validation exist.
- ChatGPT listed eight ADRs. This repo added ADR-009 pinned runtimes, ADR-010 email identity and ADR-011 MFA secret encryption.
- ChatGPT assumed FormixUI reuse. This chat vendored native-control source and banned the package dependency.

## 6. Documentation deltas from the ChatGPT package

ChatGPT generated README, AGENTS, TODO, MASTER_PLAN, IMPLEMENTATION_BACKLOG, PRD, SYSTEM_DESIGN, DATABASE_DESIGN, API_SPECIFICATION, SECURITY, TEST_PLAN, DEPLOYMENT and ADR-001–ADR-008.

This chat added or materially changed:

- [ADR-009](adr/0009-pinned-runtimes-and-packages.md)
- [ADR-010](adr/0010-global-email-identity.md)
- [ADR-011](adr/0011-mfa-secret-encryption.md)
- [FORMIXUI_AUDIT.md](FORMIXUI_AUDIT.md)
- [LOCAL_SETUP.md](LOCAL_SETUP.md)
- [MFA.md](MFA.md)
- [TENANT_OFFBOARDING.md](TENANT_OFFBOARDING.md)
- [FOUNDER_BLOCKERS.md](FOUNDER_BLOCKERS.md)
- Implemented OpenAPI at `contracts/openapi.v1.json`

## 7. Recommended next gaps to close

Engineering, still synthetic-only:

1. Attachment field metadata is defined with file-service types and limits. Record attachment linking, unlinking, authorized download, safe disposition, file cleanup and lifecycle tests are implemented. Form upload components remain E14-08. US-14-02 remains open until workflow-state editability exists. Field metadata through E09-13 is in place. Record storage through E10-15 integrity tests exists. The v1 query compiler applies tenant, record-scope and field policy, stable ID tie-breakers, signed cursors, searchable text, permission-safe lookup search, owner-scoped saved filters and justified query indexes. Query execution also enforces depth, node, page-size, timeout and per-actor rate limits. Local 10,000-row query p95 is recorded in QUERY_BENCHMARK.md. Condition documents reuse the shared v1 AST (`contracts/condition-ast.v1.json`) with documented null, date, decimal and multi-select semantics. Backend condition validation rejects hidden field references without naming IDs. Authorized backend condition evaluation is in place. Frontend preview evaluates the same condition fixtures as the backend. Field patterns and conditional required/read-only/constraint rules are enforced on record write. Form visibility and default rules retain hidden stored values, reject writes that change those values, and skip defaults/required checks while a field is hidden. A reusable condition editor validates field-rule conditions before draft save. Condition evaluation now caps depth, nodes, `in` lists and steps, returns clear type/operator/inaccessible-field errors, and rejects recursive visibility/default rule cycles. Nested, null, boundary and malformed cases have unit and property-based tests. US-13-02 is complete for field-rule configuration; form and workflow rule screens remain E14/E16. Next engineering work depends on remaining E08/E07 blockers. Draft validation is `POST /organizations/{organizationId}/applications/{applicationId}/validate` and covers current entities, fields, rules, permissions, lookup targets and navigation. View IDs must reference an active view; missing views stay invalid. Atomic publish is `POST /organizations/{organizationId}/applications/{applicationId}/publish`. Unpublish, republish and archive are `POST .../unpublish`, `.../republish` and `.../archive`. Assisted Studio UI covers setup, navigation, synthetic preview, validate/publish/lifecycle and version history. Preview isolation is in place: default synthetic samples, explicit read-only live mode, and no implicit record writes. Compatible rollback republishes an older snapshot without rewriting records. Publication tests cover invalid references, concurrent publish, unauthorized access, draft-field isolation and existing live records. Query HTTP, lookup search and owner-scoped saved-filter HTTP routes are implemented. 100k concurrent load remains E25. Team/department scope is not a pilot default. Assigned scope currently matches none until workflow tasks exist. Navigation now requires an active entity on the same application. Published application launcher, frozen navigation and generic record grids/details/create/edit screens exist. Runtime record lists now send search, equality filters, sort, page size, signed cursors and authorized lookup labels through the authorized query API, with URL state `q`, `sort`, `direction`, `filterField`, `filterValue`, `cursor`, `pageSize` and `columns`. Grids format typed values and let users hide readable columns. Runtime lists now show permitted row actions and selections and report capped bulk-delete results. Runtime lists can save, apply and delete owner-scoped saved filters, and stale saved filters or published views report incompatibility after a schema change. Runtime lists now show permission-aware export actions for actors with `record.export`; the export API remains the authority. Builders can list, create, read and PATCH draft views. Draft view preview returns synthetic sample rows and does not read live records. Runtime grid tests cover published navigation, no-access states, hidden-field omission, stable paging, bulk-delete failures, mobile overflow and keyboard sort. CSV/XLSX import format, caps, mapping and cell parsing are defined. Actor-owned import upload and preview stage parsed rows and field-ID mapping, then validate mapped rows through the record write path without creating records. Pilot import policy is create-only and all-or-nothing. Import commit jobs persist progress, bounded batches and cancellation. Downloadable CSV error reports neutralize formula-like cells. Record CSV export uses query scope, field masks and expiring actor-owned artifacts. Owner organization export adds masked records, schema versions, file metadata and attachments only for current grants. Import/export integrity tests cover invalid rows, duplicates, partial failure, retry, permission changes, cross-tenant IDs and formula injection. E06-12 two-tenant record join, file, search and export isolation tests exist.
2. Keep US-06-02 open until staged tenant purge exists. US-06-03 is complete.

Founder-side, from [FOUNDER_BLOCKERS.md](FOUNDER_BLOCKERS.md):

1. E01/E02 discovery, IP, privacy and PRD review before any real-data claim

Do not treat this review as TODO completion, customer validation, or a real-data release approval.

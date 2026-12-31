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
| ADR approval | Partial | ADR-001 through ADR-009 accepted. ADR-010 identity and ADR-011 MFA secret encryption remain Proposed |
| FormixUI audit | Partial | [FORMIXUI_AUDIT.md](FORMIXUI_AUDIT.md) exists and source was vendored. E02-08 is still unchecked pending founder confirmation |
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
| 2 | System design, schema and security | Design docs and ADRs exist; implementation only through tenancy |
| 3 | Convert requirements into backlog | `TODO.md` has 101 stories / 363 tasks |
| 4 | Working vertical slice: entity, form, submit, approve, audit | Not started. Current product is accounts + organizations only |

## 3. Source gaps G01–G50

Status meanings:

- **Open:** no implementation evidence
- **Partial:** some related code/tests exist, but the gap closure rule is not met
- **Deferred:** keep disabled until the later enablement gate

| Gap | Problem | Status after this chat | What is still missing |
|---|---|---|---|
| G01 | Cross-tenant data leakage | Partial | Org APIs, RLS, runtime role, metadata export, deletion requests, pending invitation lists and two-tenant tests for current tenancy objects exist. Record/file/search isolation and E07 are missing. E06-12 is incomplete |
| G02 | Uncontrolled schema changes | Open | No entity/schema versioning implementation |
| G03 | Broken field dependencies | Open | No field metadata engine |
| G04 | Published app changes unexpectedly | Open | No draft/publish runtime |
| G05 | Dynamic field validation bypass | Open | No record write path |
| G06 | Concurrent record changes | Open | No record versioning |
| G07 | Duplicate approvals | Open | No workflow engine |
| G08 | Workflow changes during execution | Open | No workflow instances |
| G09 | Missing approvers | Open | No approver resolution |
| G10 | Unauthorized field access | Open | Permission engine not started |
| G11 | Invalid relationship references | Open | No record links |
| G12 | Record uniqueness race | Open | No unique-value table |
| G13 | Insecure file downloads | Open | Files not implemented |
| G14 | Sensitive data in application logs | Partial | Request IDs and some redaction exist. Restricted-field and worker-log review not done |
| G15 | No historical change tracking | Open | No record revisions or protected audit |
| G16 | Backup exists but cannot restore | Open | No restore drill |
| G17 | Broken or partial imports | Open | Import not implemented |
| G18 | Excel formula injection | Open | Export not implemented |
| G19 | Poor query performance | Open | Query engine not implemented |
| G20 | Billing event duplication | Deferred | Automated billing remains disabled |
| G21 | Expired subscriptions mishandle data | Open | Entitlements not implemented |
| G22 | Tenant deletion leaves data behind | Partial | Close/reopen and [TENANT_OFFBOARDING.md](TENANT_OFFBOARDING.md) exist. Export/purge is not implemented |
| G23 | Notification delivery failure | Open | Outbox/worker not implemented |
| G24 | Timezone inconsistencies | Partial | Organization timezone is stored. Record date-only/UTC tests are missing |
| G25 | External automation loops | Deferred | General automation stays disabled |
| G26 | Webhook replay | Deferred | Webhooks stay disabled |
| G27 | Uncontrolled resource consumption | Partial | Auth/invite throttles exist. Tenant quotas are missing |
| G28 | Cross-application dependencies | Deferred | Cross-app sharing stays disabled |
| G29 | Template upgrade breaks customization | Open | No template install/upgrade |
| G30 | No configuration portability | Deferred | Package export/import is later |
| G31 | Builder modifies live customer data | Open | No builder/preview runtime |
| G32 | Cross-tenant cache leakage | Partial | Tenant cache-key helpers and reuse tests exist. Gap remains open until full cache/job evidence |
| G33 | Privileged support misuse | Open | No support-grant path |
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
| G45 | Customer accidentally deletes records | Open | No recycle bin |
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

- Default local database `businessos` still has `InconsistentMigrationHistory` and no tenancy tables. Isolated `businessos_e2e` is the reliable target.
- Destructive local reset needs founder `RESET_CONFIRM=yes`.
- Docker Desktop WSL integration for Ubuntu is enabled; native `/usr/bin/docker` works in a fresh WSL login shell. Scripts still fall back to the Windows engine if the Linux CLI cannot reach the socket.
- GitHub branch protection is unset. `gh` 2.108.0 is installed at `~/.local/bin/gh` but is not authenticated.
- Identity, tenancy, RLS, operator lifecycle, MFA hardening and secret-encryption work is on `origin/develop` at `3b3b8f9`. Later CI Fernet-key derivation, invalid-key fail-closed, default-deny API permissions, staging CSRF/TLS settings, CSP headers, `fieldId` validation errors, staging/production proxy SSL awareness, HttpOnly CSRF cookies and API `Cache-Control: no-store` are in the current develop tree for this commit/push. E04-10 CI results remain unread because the private Actions API returns 404 without GitHub authentication. After `3b3b8f9`, CI Playwright would fail closed without `IDENTITY_MFA_FERNET_KEY`; the follow-on derives a throwaway CI key.
- Git author identity is unset in this environment.
- Runtime DB role is `businessos_app`; migrate/seed still use the owner role.
- Invitation accept needed a reviewed security-definer lookup because RLS hides invitation rows without tenant context.
- Privileged MFA currently means `is_staff` / `is_superuser` until tenant roles exist. Django `/admin/login/` previously created a session without the MFA challenge; MFA-enabled sessions now need verification. Tenant, identity user and bootstrap seed admin pages return 403, and Django Group admin is unregistered. Re-enrollment and confirm cannot disable an already enabled authenticator or rotate its recovery codes. Lost-device reset uses operator `manage.py disable_mfa` after out-of-band identity checks. Unenrolled privileged sessions can enroll MFA; organization, operator and Django admin routes stay closed until enrollment is confirmed. TOTP secrets are encrypted at rest; ADR-011 for that dependency is still proposed.
- Staff operators can suspend, unsuspend and mark deleted through reviewed `/api/v1/operator/organizations/{id}/suspend`, `/unsuspend` and `/mark-deleted` routes. Those routes return organization metadata only and do not grant tenant record access. Mark-deleted does not purge rows.
- E06-12 cannot finish until record joins and tenant exports exist.
- E05 and E06 parent stories remain incomplete even where child tasks are ticked.
- E07 cannot honestly start until E06 isolation evidence is complete.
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

1. Finish E06-12 after record joins and record/file export paths exist, or keep E06 open and do not start E07 until isolation evidence is complete.
2. Read GitHub Actions for E04-10 after authenticating `gh` or opening the private Actions page. `develop` was previously pushed at `3b3b8f9`. After this hardening is on the remote, CI Playwright can derive the throwaway Fernet key.
3. Keep E07 as the next isolation/authorization epic after E06.

Founder-side, from [FOUNDER_BLOCKERS.md](FOUNDER_BLOCKERS.md):

1. Branch protection / GitHub admin
2. Commit and push authorization
3. ADR-010 and ADR-011 decisions
4. Local DB reset authorization if the default database should be repaired
5. E01/E02 discovery, IP, privacy and PRD review before any real-data claim

Do not treat this review as TODO completion, customer validation, or a real-data release approval.

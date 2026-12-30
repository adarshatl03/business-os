# Coding agent instructions — BusinessOS

These instructions apply to the entire repository unless a more specific repository instruction narrows the implementation scope. This is a planning baseline, not evidence of an initialized application.

## Read before editing

Read [README](README.md), [PRD](docs/PRD.md), [system design](docs/SYSTEM_DESIGN.md), [database](docs/DATABASE_DESIGN.md), [API](docs/API_SPECIFICATION.md), [security](docs/SECURITY.md), [test plan](docs/TEST_PLAN.md), [deployment](docs/DEPLOYMENT.md), [ADRs](docs/adr/README.md) and the relevant story/task in [TODO](TODO.md). Inspect the actual repository, available runtimes, lockfiles, scripts, existing changes and tests. Do not infer that a planned directory or command exists.

## Work protocol

- Select the requested story/task IDs and verify their prerequisites. If asked to proceed autonomously, choose the earliest feasible unblocked engineering task; do not mark founder/customer/legal decisions complete on the founder's behalf.
- State the intended scope and relevant contracts. Implement the smallest complete vertical change, including tests and documentation. Preserve unrelated work and avoid broad rewrites, dependency upgrades and formatting churn.
- Follow installed package managers and scripts. If project initialization is requested, select and pin compatible supported versions and record choices in an ADR and README. Do not silently introduce a parallel stack.
- Use synthetic fixtures. Never copy employer code, real customer records, secrets or production databases into the repository, tests, prompts or logs. Check licenses before reusing FormixUI or third-party components.
- Run the relevant checks using available tools. Record actual commands, exit codes, results, limitations and evidence. Never claim tests were run when only written. If a test fails, investigate and fix within scope or report the blocker. No disabling tests to obtain a green result.
- Update only the appropriate TODO checkboxes after acceptance criteria and shared definition of done are met; keep all story/task/test IDs stable. Do not tick parent stories while required child work is incomplete. Record remaining gaps and proposed follow-up explicitly.
- Do not deploy, run destructive migrations, delete data, incur cloud costs or modify external systems without appropriate authorization. Never bypass a real-data release gate for a demo.

## Architecture invariants

- Organization is the isolation boundary. All tenant-owned resource reads, writes, joins, jobs, files, caches, exports and searches must be scoped and authorized. Never trust a client-supplied tenant ID or role. Default deny; apply record scope and field permissions consistently.
- Use a Django modular monolith and a metadata-driven Next.js runtime. No hardcoded purchase-specific rules in generic services. Keep UI independent of persistence internals; do not rely on client-side validation or hidden controls for security.
- Stable UUID metadata identities, immutable published versions, draft isolation, version-pinned workflows, controlled migrations. Do not mutate a published snapshot or rewrite history to fix a new configuration.
- PostgreSQL relational invariants + JSONB dynamic values; canonical field IDs as keys; Decimal/string wire values for money; UTC instants and explicit date-only semantics. Use parameterized queries and bounded typed expressions, never eval or arbitrary tenant SQL/code.
- Server-side application services own business invariants. Route every workflow transition through the same atomic service. Use consistent lock order, optimistic record versions, idempotency and an outbox for deferred external effects. Assume at-least-once delivery.
- Authentication, authorization, audit, quota checks and safe errors cannot be deferred for real-data features. Privileged operators do not implicitly gain production record access.

## Coding conventions (proposed, verify during E04)

Frontend: TypeScript strict mode, feature-based components, explicit typed API client, accessible controls, localized text, loading/empty/error states, server-authorized actions, query keys scoped to organization. Backend: explicit serializers and service functions, tenant-aware repositories/querysets, short transaction boundaries, structured error codes, migrations committed with model changes. Prefer shared schema fixtures over duplicate unverified TS/Python logic. Keep API, metadata schema versions and client types synchronized. Avoid speculative abstractions and dependency bloat.

## Required verification by change type

| Change | Minimum evidence |
|---|---|
| Metadata/form/rule | Valid + invalid configuration, TS/Python shared fixtures, publish compatibility |
| Tenant/permission | Positive and negative two-tenant tests, indirect access and revocation |
| Record/database | DB constraints, stale version, concurrent integrity, migration/recovery where applicable |
| Workflow/jobs | Guard branches, invalid transition, duplicate/concurrent request, outbox failure/retry |
| UI | Relevant unit/E2E checks, keyboard/error behavior, narrow viewport |
| API | Contract tests, malformed payloads, auth/tenant checks, error codes |
| Operations | Staging smoke evidence, backward compatibility, restore/runbook update if relevant |

## Task completion report

Use the following format in the final report and attach evidence to the task:

```text
Story / task IDs:
Changes and rationale:
Files modified:
Verification commands and actual results:
Security / migration / compatibility impact:
Acceptance criteria satisfied:
Remaining failures, blockers or unverified assumptions:
TODO status changes and evidence:
Recommended next unblocked task:
```

Do not treat documentation generation, example JSON, illustrative SQL, mock data or an unexecuted test plan as implemented product functionality.

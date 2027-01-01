# Dynamic Business Workflow Builder — Detailed TODO & Delivery Backlog

**Version:** 1.0 · **Status:** proposed / not started · **Source:** [Master Product, Architecture & Execution Plan](./MASTER_PLAN.md) (30 December 2026).

This is an implementation-oriented decomposition of the source plan for a solo founder. It includes business discovery, product design, engineering, security, QA, operational readiness and post-MVP growth. All checkboxes start unchecked: no repository audit, development, tests, customer validation or release has been performed by creating this file.

## How to use this backlog

- Task ID `E##-##` is stable. Use it in commits, PRs, issues and test evidence. Epic prerequisites are minimum dependencies; tasks may overlap when contracts are agreed. Within an epic, implement foundational tasks first and test incrementally.
- P0 = required for the applicable first commercial scope; P1 = V1 growth; P2 = V2; P3 = V3. Any unused P0 feature must be explicitly excluded in the PRD and remain disabled. Security, data integrity, privacy and recovery gates for real customer data cannot be deferred by calling a release a pilot.
- Owner defaults to **Founder (unassigned external review where required)**; reassign if a team forms. Status is Open until verified. For each task, record estimate, actual effort, PR/reference, test output or other evidence, and blocker in the issue tracker. Check a box only after its acceptance is demonstrated.
- The source assumes 2 hours/day × 6 days/week = 12 hours/week, 516 base hours + 30% contingency ≈ 671 hours / 56 weeks. That estimate applies to a narrow assisted MVP, **not** the entire backlog. Re-estimate after discovery and the first vertical slice; the detailed checklist exposes extra work not separately estimated in the source.
- Use synthetic data for prototype and engineering tests. No real customer data until the applicable security, privacy, backup and operational gates are met. Do not enable automated billing/webhooks or advanced automation before their own checks pass.

## Release gates and delivery sequence

| Gate | Required outcome | Evidence / blocking condition |
|---|---|---|
| A — Validate | Specific buyer, pain, price and pilot scope | Interview/demo records; credible paid-pilot opportunity; reviewed PRD |
| B — Foundation | Isolated organizations and secure accounts | Two-tenant negative tests; reviewed SDD and working CI |
| C — Data | Generic entity, field and record engine | CRUD/integrity/query/migration tests |
| D — Runtime | Published app generated from metadata | Form/grid demo; backend validation; accessibility checks |
| E — Vertical slice | Purchase approval end to end | Both amount branches; reject/resubmit; concurrency; pinned versions; audit |
| F — Safe pilot | Security, files, backup/restore, privacy and commercial controls | No unresolved critical isolation/data loss issue; applicable test evidence; reviewed customer agreement |
| G — Commercial MVP | Real pilot, UAT, stability and go/no-go | Passing mandatory tests; customer sign-off; support and cost data |
| H — Growth | V1–V3 released incrementally | Demonstrated demand, dedicated acceptance tests and gated rollout |

### Recommended first vertical slice (synthetic data only)

E01 → E02 → E03/E04 → E05/E06/E07 → minimal E08/E09/E10/E11/E12 → E13/E14/E15 → E16 → E21. Use an assisted configuration UI and minimal test notifications/files as needed. Complete E17–E25 and all relevant production controls before introducing real customer data. Continue testing/security work throughout; the epic order is not a license to postpone controls.

**Explicit exclusions for the first assisted pilot:** full ERP/CRM/HRMS, public marketplace, arbitrary code execution, custom domains/enterprise SSO, native apps, AI generation, sophisticated visual canvas, advanced automations and unnecessary distributed infrastructure. Automated billing may be deferred only if manual billing and server-side entitlement/expiry policies are operational and gateway endpoints are not exposed.

## Epic index

| Epic | Title | Priority | Prerequisites | Tasks |
|---|---|---|---|---:|
| E01 | Market discovery and paid pilot validation | P0 | None | 13 |
| E02 | PRD, release scope and founder constraints | P0 | E01 (discovery findings) | 12 |
| E03 | System design and architecture decisions | P0 | E02 | 14 |
| E04 | Repository, local development and CI foundation | P0 | E02, E03 | 13 |
| E05 | Identity, session and account lifecycle | P0 | E03, E04 | 10 |
| E06 | Tenant isolation and organization lifecycle | P0 | E03, E04, E05 | 12 |
| E07 | Permission engine and protected audit foundation | P0 | E03, E06 | 12 |
| E08 | Application metadata and publication lifecycle | P0 | E03, E06, E07 | 12 |
| E09 | Entity and field metadata builder | P0 | E08 | 13 |
| E10 | Dynamic record storage and integrity | P0 | E07, E09 | 15 |
| E11 | Schema evolution, dependency graph and migration | P0 | E08, E09, E10 | 12 |
| E12 | Typed query engine, record search and pagination | P0 | E07, E10 | 11 |
| E13 | Shared rule evaluator and validation engine | P0 | E09, E10, E12 | 10 |
| E14 | Metadata-driven form runtime and assisted designer | P0 | E08, E09, E10, E13 | 13 |
| E15 | View builder, application runtime and data grids | P0 | E08, E12, E14 | 10 |
| E16 | Workflow definitions, approval engine and task inbox | P0 | E07, E08, E10, E13, E15 | 18 |
| E17 | Files and attachment lifecycle | P0 | E06, E07, E10 | 10 |
| E18 | Import, export and data portability | P0 | E07, E10, E12, E17 | 11 |
| E19 | Durable events, notifications and background processing | P0 | E06, E07, E10, E16 | 11 |
| E20 | Security hardening and operational controls | P0 | E05–E19 as applicable; start threat modelling in E03 | 14 |
| E21 | Pilot template and end-to-end vertical slice | P0 | E08–E19 as applicable | 12 |
| E22 | Subscription, entitlements, usage and billing | P0 | E06, E07, E19, E21 scope | 12 |
| E23 | Infrastructure, deployment, observability and recovery | P0 | E04, E06, E19; release after E20 | 12 |
| E24 | Privacy, legal, support and tenant offboarding | P0 | E02, E06, E17–E23 | 11 |
| E25 | Test matrix, performance and accessibility verification | P0 | E04 onward; final verification after E20–E24 | 16 |
| E26 | Pilot onboarding, commercial launch and customer feedback | P0 | E01, E21–E25 | 12 |
| E27 | V1 self-service builders and organization growth | P1 | Commercial MVP gates; E08–E15 | 12 |
| E28 | V1 advanced workflows, automation and reporting | P1 | E16, E19, E27 relevant metadata contracts | 13 |
| E29 | V2 connected Business OS | P2 | E27–E28 and validated demand | 9 |
| E30 | V3 enterprise and ecosystem capabilities | P3 | E29 and demonstrated enterprise demand | 8 |

**Implementation tasks:** 363 across 30 epics (excludes verification appendices and release sign-offs).

---

# Stage A — Discovery and product definition

**Indicative timing:** Weeks 1–2 (ongoing). **Exit:** A paid-pilot opportunity and reviewed PRD; no large build commitment before validation.

## E01 — Market discovery and paid pilot validation

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** None · **Source:** §1–3, §21–23, §31–32.

**Acceptance / definition of done:** One buyer agrees to a scoped paid pilot or provides credible written purchase intent; otherwise revise the problem and repeat discovery.

- [ ] **E01-01** — Define ICP: Kerala construction/service SMEs with 10–50 staff, recurring purchase approvals, decision-maker and a budget.
- [ ] **E01-02** — Build a lead list of 50 businesses with business contact channels, decision-maker role, process hypothesis and outreach status.
- [ ] **E01-03** — Prepare interview script covering existing spreadsheet/manual process, monthly volume, approval roles, errors, delays, current cost and purchase authority.
- [ ] **E01-04** — Interview 20 decision-makers and record anonymized observations; distinguish actual pain from opinions about the proposed product.
- [ ] **E01-05** — Collect sample redacted purchase forms and process maps with permission; record current baseline turnaround and rework.
- [ ] **E01-06** — Compare the source plan's seven competitor products against the same use case, including setup burden, supported workflows, pricing structure and export; date the evidence.
- [ ] **E01-07** — Test all eight differentiation hypotheses in source §3; mark each confirmed, contradicted or unknown with evidence.
- [ ] **E01-08** — Define the buyer's expected measurable benefit, replacement cost and minimum viable subscription willingness.
- [ ] **E01-09** — Build a clickable purchase-request prototype with requester, manager, finance and administrator journeys; use synthetic data.
- [ ] **E01-10** — Demo the prototype to five businesses; record objections, scope changes and price responses.
- [ ] **E01-11** — Test setup fee and monthly fee separately; track proposed price, counteroffer and outcome.
- [ ] **E01-12** — Seek three pilot commitments; document at least one credible paid-pilot opportunity with scope, decision-maker and next step.
- [ ] **E01-13** — Write a go/no-go discovery decision; pivot if no repeatable problem or payment intent emerges.

## E02 — PRD, release scope and founder constraints

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E01 (discovery findings) · **Source:** §2, §24–26, §30, §32, §33/Immediate deliverables.

**Acceptance / definition of done:** PRD reviewed against pilot needs; MVP versus V1–V3 scope and success criteria explicitly agreed.

- [ ] **E02-01** — Document user personas: owner, builder, requester, manager, finance approver, auditor and platform operator.
- [ ] **E02-02** — Write user journeys and acceptance scenarios for purchase request from setup to audited final outcome.
- [ ] **E02-03** — Define assisted MVP scope, supported field subset, fixed pilot template, tenant/user/record limits and exclusions.
- [ ] **E02-04** — Freeze release classification: prototype (synthetic only), assisted pilot (real data gates), commercial MVP, V1, V2 and V3.
- [ ] **E02-05** — Resolve conflicts between full P0 inventory and narrower pilot scope; defer only with rationale and owner, never waive isolation/security gates for real data.
- [ ] **E02-06** — Define initial manual configuration process versus customer self-service responsibilities.
- [ ] **E02-07** — Review employment agreement, side-work restrictions and IP ownership; use personal accounts, code and equipment only.
- [ ] **E02-08** — Audit FormixUI source, license, dependency licenses, accessibility, compatibility and reuse suitability; record fallback components if needed.
- [ ] **E02-09** — Define customer data classes permitted in pilot; exclude high-risk identity/bank/medical documents unless separately approved and safeguarded.
- [ ] **E02-10** — Draft PRD in docs/requirements with scope, exclusions, user stories, business rules, NFRs and pilot success metrics.
- [ ] **E02-11** — Establish backlog owner, issue template, acceptance/evidence fields and change-control procedure; assign IDs from this checklist.
- [ ] **E02-12** — Set 12 hours/week as a planning capacity, reserve support and rework time, estimate actual backlog after the first vertical slice.

- [ ] **GATE-A** — Review all applicable acceptance criteria, attach evidence, document unresolved blockers and approve this stage before dependent production rollout.

---

# Stage B — Architecture and engineering foundation

**Indicative timing:** Weeks 3–6 (illustrative). **Exit:** Architecture decisions, runnable repository and verified two-tenant identity/authorization foundation.

## E03 — System design and architecture decisions

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E02 · **Source:** §13–19, §28, Immediate deliverables.

**Acceptance / definition of done:** SDD and ADRs define boundaries, contracts, failure modes and tradeoffs before schema and engine implementation.

- [ ] **E03-01** — Write system context and container diagrams for Studio, Runtime, Admin, API, PostgreSQL, storage and workers.
- [ ] **E03-02** — Define Django modular monolith boundaries, dependency directions and service APIs; prohibit business logic in HTTP controllers or UI only.
- [ ] **E03-03** — Decide workspace versus organization ownership and whether entities can be shared across applications later.
- [ ] **E03-04** — Define immutable IDs and version model for entities, fields, forms, views, rules, workflows and application snapshots.
- [ ] **E03-05** — Design JSONB payload schema plus relational record links, unique values, revision history and tenant-aware constraints.
- [ ] **E03-06** — Decide index strategy, query AST, supported operators, type coercion, null/empty semantics and query limits.
- [ ] **E03-07** — Write authorization policy precedence, default deny, record scopes and field mask rules; separate builders from production data readers.
- [ ] **E03-08** — Model transaction boundaries for writes, approvals, outbox events, unique values and auto-number generation.
- [ ] **E03-09** — Design schema migration, compatibility checks, rollback/recovery and historical record interpretation.
- [ ] **E03-10** — Define API versioning, validation error structure, pagination, request IDs, concurrency and idempotency contract.
- [ ] **E03-11** — Design asynchronous tenant context, job retries, scheduling and external side-effect delivery semantics.
- [ ] **E03-12** — Define threat model and abuse cases: tenant escape, IDOR, export leaks, cache leaks, injection, privilege escalation, file and webhook abuse.
- [ ] **E03-13** — Record technology choices and rejected alternatives as ADRs, including shared DB + RLS, JSONB vs EAV, state machine vs BPMN, and deferred infrastructure.
- [ ] **E03-14** — Write SDD and review against all 50 source gaps; create testable acceptance criteria for design decisions still unresolved.

## E04 — Repository, local development and CI foundation

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E02, E03 · **Source:** §14–15, §18, §29.

**Acceptance / definition of done:** Clean checkout runs web/API/database and automated checks; no secrets committed.

- [ ] **E04-01** — Initialize private repository or authorized repository with license, README, contribution rules and branch protection.
- [ ] **E04-02** — Create apps/web, apps/api, packages, templates, infrastructure, docs and tests/e2e directories as needed.
- [ ] **E04-03** — Initialize Next.js/TypeScript and Django/DRF projects; choose mutually compatible supported versions and commit lockfiles.
- [ ] **E04-04** — Configure Tailwind and FormixUI adapter, React Hook Form/Zod, TanStack Query/Table and Zustand only where required.
- [ ] **E04-05** — Configure PostgreSQL local container, migrations, seed script and health checks; add optional worker/storage services only when used.
- [ ] **E04-06** — Define .env.example and separate local, test, staging, production settings; keep credentials out of Git and client bundles.
- [ ] **E04-07** — Create Docker Compose and reproducible startup/reset commands with explicit destructive-action warnings.
- [ ] **E04-08** — Configure lint, formatting, type checks, frontend tests and Pytest; include PostgreSQL integration tests rather than SQLite-only tests.
- [ ] **E04-09** — Set up Playwright harness with test fixtures and isolated test database/tenants.
- [ ] **E04-10** — Configure CI to run checks, build packages and scan dependencies/secrets; pin CI permissions and protect release credentials.
- [ ] **E04-11** — Generate typed API client or shared OpenAPI contract; add schema change checks.
- [ ] **E04-12** — Add structured logs with request IDs, safe error handling and minimal health/readiness endpoints.
- [ ] **E04-13** — Document local setup, test commands, migration procedure and troubleshooting; verify with fresh checkout.

## E05 — Identity, session and account lifecycle

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E03, E04 · **Source:** §5, §13, §17.

**Acceptance / definition of done:** Verified users can sign in/out safely, revoked sessions cannot access private APIs, and privileged accounts use MFA before real-data release.

- [ ] **E05-01** — Define custom user model before initial migration; decide normalized email identity, verification and account states.
- [ ] **E05-02** — Implement signup, verification token expiry/single use, resend throttling and email enumeration-safe responses.
- [ ] **E05-03** — Implement login/logout and secure session or token strategy; use secure HTTP-only cookies and CSRF controls where applicable.
- [ ] **E05-04** — Implement forgot/reset password with time-limited single-use tokens and session revocation policy.
- [ ] **E05-05** — Implement session expiry, revocation, logout across devices and deactivated-user rejection.
- [ ] **E05-06** — Add login rate limiting, brute-force protection, strong password hashing and generic authentication errors.
- [ ] **E05-07** — Implement MFA for platform admins and other privileged users before real customer data; define recovery and reset procedure.
- [ ] **E05-08** — Build sign-up, verification, login, password reset, profile and session UI with accessibility and error states.
- [ ] **E05-09** — Add route guards and API authentication middleware; avoid treating frontend guards as authorization.
- [ ] **E05-10** — Write integration tests for token replay, CSRF, revoked sessions, inactive users and login abuse.

## E06 — Tenant isolation and organization lifecycle

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E03, E04, E05 · **Source:** §5, §13, §17, §19.

**Acceptance / definition of done:** Two tenants are isolated at API, SQL, cache and worker levels; membership revocation is effective on subsequent requests.

- [ ] **E06-01** — Create organizations, memberships, invitations and default workspace models with immutable tenant IDs.
- [ ] **E06-02** — Implement transactional organization registration and initial owner/default workspace provisioning.
- [ ] **E06-03** — Implement member invitations, expiry, revocation, acceptance and duplicate invitation handling.
- [ ] **E06-04** — Implement tenant switching and active membership resolution on each request; never trust arbitrary tenant headers/subdomains.
- [ ] **E06-05** — Build organization list/switcher, member list, invitation, role assignment and settings UI.
- [ ] **E06-06** — Implement owner transfer with explicit authorization and prevent accidental removal of last owner.
- [ ] **E06-07** — Implement suspended, active, closing and deleted tenant states; define permitted actions for each.
- [ ] **E06-08** — Design tenant export and deletion orchestration; integrate with E19 and E24 rather than deleting blindly.
- [ ] **E06-09** — Add tenant-aware foreign keys and constraints; enable RLS on applicable tenant-owned tables with least-privilege runtime role.
- [ ] **E06-10** — Use transaction-scoped tenant context for pooled database connections; reset context safely; use separate migration/admin roles without granting runtime bypass.
- [ ] **E06-11** — Scope cache keys, file paths, search, logs and background jobs by validated tenant identity.
- [ ] **E06-12** — Write two-tenant fixtures and tests for direct IDs, guessed IDs, lists, joins, exports, connection reuse and cache contamination.

## E07 — Permission engine and protected audit foundation

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E03, E06 · **Source:** §13, §17, §20.

**Acceptance / definition of done:** Default deny; builder access does not grant record access; every protected operation is authorized and tested.

- [ ] **E07-01** — Create role, role assignment, policy and field permission metadata; seed owner, builder, manager, employee and auditor roles.
- [ ] **E07-02** — Define role precedence and explicit allow/deny resolution across organization, workspace, application, entity, record, field and workflow.
- [ ] **E07-03** — Implement central authorization service for CRUD, publish, export, attach, transition, task and support operations.
- [ ] **E07-04** — Implement record scopes for own, permitted team/department and all permitted records; apply to querysets before pagination/aggregation.
- [ ] **E07-05** — Implement field read masks and write allowlists; reject hidden/restricted fields even in raw API, bulk/import or workflow requests.
- [x] **E07-06** — Define behavior when filters, sorting, formulas, lookup labels or counts reference inaccessible fields; prevent indirect disclosure.
- [ ] **E07-07** — Implement assignment and revocation with cache invalidation and session/membership revalidation.
- [ ] **E07-08** — Build role assignment and permission matrix UI with confirmation and clear effective-access summaries.
- [ ] **E07-09** — Implement audit event contract: tenant, actor, target, event, time, request ID, safe before/after details and reason.
- [ ] **E07-10** — Protect audit storage from normal modification/deletion; restrict audit reads and redact sensitive values.
- [ ] **E07-11** — Add controlled support access procedure with scoped time limit, reason, explicit authorization and audit; no blanket impersonation.
- [ ] **E07-12** — Create a permission test matrix spanning every API surface and each seeded role; test negative paths before adding real data.

- [ ] **GATE-B** — Review all applicable acceptance criteria, attach evidence, document unresolved blockers and approve this stage before dependent production rollout.

---

# Stage C — Dynamic application and data engine

**Indicative timing:** Weeks 7–13 (illustrative). **Exit:** A new entity runs through generic CRUD with validated schema and tenant-safe queries.

## E08 — Application metadata and publication lifecycle

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E03, E06, E07 · **Source:** §6, §17, §19.

**Acceptance / definition of done:** A draft can be edited without affecting a published app; publication is atomic and invalid dependencies block it.

- [ ] **E08-01** — Create application, navigation, application version and draft metadata models with tenant ownership.
- [ ] **E08-02** — Implement create blank app, update name/description/icon and application list/detail.
- [ ] **E08-03** — Implement application menu items and ordering with entity/view references.
- [ ] **E08-04** — Implement attach/detach entity metadata and validate dependency impact before removal.
- [ ] **E08-05** — Define immutable published snapshot structure and version identifiers; keep draft revisions distinct from published runtime.
- [x] **E08-06** — Implement draft validation across entities, fields, views, forms, rules, workflows and permissions; report actionable errors.
- [x] **E08-07** — Implement atomic publish API with expected draft revision to prevent concurrent publication conflicts.
- [x] **E08-08** — Implement unpublish, republish and archive transitions; preserve historical records and active workflow visibility according to policy.
- [x] **E08-09** — Build simple assisted Studio UI for application setup, version history, preview and publish; no advanced canvas required for pilot.
- [x] **E08-10** — Isolate previews using synthetic/test data or explicit authorized read-only mode; never mutate live records implicitly.
- [x] **E08-11** — Define rollback as controlled republishing of a compatible snapshot, not blind schema reversal.
- [x] **E08-12** — Test invalid references, concurrent publish, unauthorized access, draft visibility and existing live behavior.

## E09 — Entity and field metadata builder

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E08 · **Source:** §7, §16–17.

**Acceptance / definition of done:** Supported entities and field types can be configured without new code; metadata rejects invalid definitions.

- [ ] **E09-01** — Implement entity and entity version schemas; generate immutable entity/field IDs and tenant-scoped unique aliases.
- [ ] **E09-02** — Implement field metadata contract for label, description, type, required, unique, read-only, searchable, indexed, defaults, validation and status.
- [ ] **E09-03** — Implement text family: single-line, multiline, email, URL and phone with length/format constraints.
- [ ] **E09-04** — Implement numeric family: integer, decimal, currency and percentage with precision, scale and range definitions.
- [ ] **E09-05** — Implement date, time and datetime metadata; define date-only versus tenant timezone/UTC timestamp behavior.
- [ ] **E09-06** — Implement dropdown, radio, checkbox group, multi-select and boolean/toggle fields with stable option IDs.
- [ ] **E09-07** — Implement user/record lookup definitions and allowed target entity constraints.
- [ ] **E09-08** — Implement server-controlled system fields: IDs, created/updated dates, actors, auto-number and workflow status.
- [x] **E09-09** — Define attachment/image metadata and allowed types/limits; integrate file service E17.
- [ ] **E09-10** — Implement field defaults and type-specific option schemas; reject incompatible configurations.
- [ ] **E09-11** — Build simple entity list/editor and field add/edit/reorder UI; distinguish entity storage metadata from form layout.
- [ ] **E09-12** — Implement deprecation/archive flags, alias policy and historical option display without data destruction.
- [ ] **E09-13** — Write tests for malformed metadata, duplicate keys, default/type mismatches, invalid option references and restricted field changes.

## E10 — Dynamic record storage and integrity

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E07, E09 · **Source:** §7, §16–17, §19.

**Acceptance / definition of done:** Generic CRUD persists typed, validated data; concurrency, uniqueness and relationships remain correct under parallel requests.

- [ ] **E10-01** — Create entity_records with tenant/entity/schema version, JSONB payload, record version, audit timestamps and soft-delete metadata.
- [ ] **E10-02** — Define canonical serialization keyed by immutable field ID; define null, missing, empty string, list and decimal semantics.
- [ ] **E10-03** — Implement authoritative backend field validation/coercion; reject unknown, disallowed and invalid field values.
- [ ] **E10-04** — Implement generic create/read/update/delete service and REST endpoints; never generate arbitrary SQL from user metadata.
- [ ] **E10-05** — Implement PATCH semantics, server-generated defaults and system field protections.
- [ ] **E10-06** — Use decimal-safe storage/calculation and validate currency precision and range on the server.
- [ ] **E10-07** — Create record_links and tenant-aware relationship constraints; validate source and target record types and allowed cardinality.
- [ ] **E10-08** — Implement lookup deletion behavior (restrict by default or explicit approved policy), circular reference checks and missing-target display.
- [ ] **E10-09** — Create record_unique_values or equivalent transactional uniqueness enforcement with normalization and defined null/deleted-record semantics.
- [ ] **E10-10** — Implement atomic auto-number sequence allocation and clarify whether gaps are permitted.
- [ ] **E10-11** — Implement optimistic concurrency using expected record version or ETag; return a documented conflict response without lost updates.
- [ ] **E10-12** — Implement idempotency key contract for create/retry-sensitive mutations; reject reuse with incompatible payloads.
- [ ] **E10-13** — Implement revision history with protected snapshots/diffs and safe access; link audit events to mutations.
- [ ] **E10-14** — Implement soft deletion, recycle bin, restore validation and purge rules; handle dependent records and uniqueness conflicts on restore.
- [ ] **E10-15** — Test simultaneous creates/updates, invalid lookups, required fields, restricted writes, decimals, timezones and rollback on errors.

## E11 — Schema evolution, dependency graph and migration

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E08, E09, E10 · **Source:** §7, §15–17, §20.

**Acceptance / definition of done:** Safe changes preserve existing data; incompatible changes cannot publish without a validated migration/recovery plan.

- [x] **E11-01** — Build dependency scanner for field IDs in rules, forms, views, lookup links, workflow guards, permissions and templates.
- [x] **E11-02** — Allow label changes without rewriting stored values; define versioned API alias changes and client compatibility.
- [x] **E11-03** — Block removal of referenced fields; expose dependency report and archive option.
- [x] **E11-04** — Implement historical option preservation for removed/renamed choices.
- [x] **E11-05** — Classify schema changes as compatible or migration-required, including type conversion, precision, required/unique and relationship changes.
- [x] **E11-06** — Implement dry-run migration with impacted record count, invalid rows, suggested backfill and explicit approval.
- [x] **E11-07** — Implement bounded transactional or resumable migration execution; define concurrency policy and prevent partially published versions.
- [x] **E11-08** — Store per-record schema version and interpret historic records correctly; define reads during migration.
- [ ] **E11-09** — Define workflow-instance compatibility and rule/form references when schemas evolve; block changes that invalidate active instances.
- [x] **E11-10** — Implement rollback/recovery strategy with backup verification and tested restoration; document irreversible transforms.
- [x] **E11-11** — Add migration history, actor, progress, failures and reconciliation report.
- [x] **E11-12** — Test rename, archive, failed conversion, new required field, failed publication, concurrent update and recovery after interrupted migration.

## E12 — Typed query engine, record search and pagination

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E07, E10 · **Source:** §9, §16–19, §28.

**Acceptance / definition of done:** Authorized filters and sorts work predictably on realistic data without exposing restricted records or fields.

- [ ] **E12-01** — Define query AST with allowlisted operators per data type and explicit AND/OR nesting semantics.
- [ ] **E12-02** — Validate field IDs, filter values, sort keys, requested columns, relationship depth and page size.
- [ ] **E12-03** — Compile queries using ORM/parameterized SQL; prohibit raw customer SQL and unsafe interpolation.
- [ ] **E12-04** — Apply tenant, record and field policies to search, filter, sorting, count, aggregates and lookup queries before returning results.
- [ ] **E12-05** — Define stable sorting with deterministic ID tie-breaker and pagination contract; test duplicates/null ordering.
- [ ] **E12-06** — Implement searchable field configuration, text search, typed numeric/date comparisons and option filters.
- [ ] **E12-07** — Implement user/record lookup search with permission-safe labels, pagination and missing/deleted handling.
- [ ] **E12-08** — Add saved filter ownership, validation and version compatibility.
- [ ] **E12-09** — Create tenant/entity indexes and justified JSONB/expression indexes; inspect query plans on representative workloads.
- [ ] **E12-10** — Enforce query complexity, max rows, timeout and rate limits; return safe errors for unsupported queries.
- [ ] **E12-11** — Benchmark with seeded representative data and document load, query mix and p95 latency; optimize based on measured evidence.

- [ ] **GATE-C** — Review all applicable acceptance criteria, attach evidence, document unresolved blockers and approve this stage before dependent production rollout.

---

# Stage D — Rules, forms and runtime views

**Indicative timing:** Weeks 14–19 (illustrative). **Exit:** Published app renders usable forms and grids from metadata.

## E13 — Shared rule evaluator and validation engine

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E09, E10, E12 · **Source:** §7–10, §11.

**Acceptance / definition of done:** Identical fixtures evaluate consistently in UI and API, with backend authority and no executable customer code.

- [ ] **E13-01** — Define versioned typed AST for field references, literals, comparisons, boolean groups and permitted operators.
- [ ] **E13-02** — Define semantics for missing/null, type conversion, dates/timezones, decimal comparison and multi-select containment.
- [ ] **E13-03** — Implement backend validator for AST structure, types, field existence, reference permissions and size/depth limits.
- [ ] **E13-04** — Implement backend evaluation with allowlisted operations; reject arbitrary JavaScript/Python or eval.
- [ ] **E13-05** — Implement frontend equivalent or constrained preview evaluator; use common fixtures to detect drift.
- [ ] **E13-06** — Implement field validation rules for length, range, regex restrictions, conditional required/read-only and cross-field constraints.
- [ ] **E13-07** — Implement form visibility/default rules and document whether hidden values are retained, cleared or rejected; enforce authoritative constraints server-side.
- [ ] **E13-08** — Provide reusable condition editor for form, query and workflow configuration; validate before publish.
- [ ] **E13-09** — Add execution caps and clear errors for invalid types, unknown operators, inaccessible fields and recursive references.
- [x] **E13-10** — Build unit and property-based tests for nested logic, boundary values, nulls and malformed expressions.

## E14 — Metadata-driven form runtime and assisted designer

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E08, E09, E10, E13 · **Source:** §8, §19.

**Acceptance / definition of done:** Published create/edit/view forms render without entity-specific code and enforce server-backed validation/permissions.

- [x] **E14-01** — Define form version schema separate from entity definition, referencing stable field IDs and layout nodes.
- [x] **E14-02** — Build reusable field component registry/adapters; implement every supported pilot field type with loading/error/disabled states.
- [x] **E14-03** — Integrate React Hook Form and Zod for UX validation; map backend error codes to individual fields and form errors.
- [x] **E14-04** — Implement responsive columns, groups, sections, field insertion and ordering using basic controls.
- [x] **E14-05** — Implement create/edit/view modes, server-provided defaults and permission-aware field visibility/read-only rendering. Evidence: draft and published form runtime endpoints apply create/edit/view modes, server defaults and permission-aware field omission or locking. Studio mode preview uses the saved draft layout without writing live records. Publish freezes form versions; rollback restores them. Verified: `check.sh` exit 0, Pytest 458 passed, Vitest 78 passed, OpenAPI matched. Browser create/edit/view preview, default title, keyboard submit, view locking and 390×844 stacking were confirmed. US-14-02 stays open.
- [x] **E14-06** — Implement conditional show/hide, required/read-only and cross-field rules with cycle detection and predictable evaluation order. Evidence: form runtime projects readable visibility, required, read-only and constraint rules; the mode preview evaluates them live and omits hidden fields from submit. Unreadable rule dependencies fail closed. Cycles are rejected. Verified: `check.sh` exit 0, Pytest 460 passed, Vitest 82 passed, OpenAPI matched. Browser show/hide, required-when, keyboard submit, view locking and 390×844 stacking were confirmed. US-14-02 stays open.
- [x] **E14-07** — Implement lookup selectors using authorized paginated query endpoints; handle stale/removed options gracefully. Evidence: lookup selectors search authorized paginated lookup endpoints, store UUID values, and keep missing targets as `Unavailable lookup`. Draft preview stays isolated from live lookups. Verified: `check.sh` exit 0, Pytest 463 passed, Vitest 85 passed, OpenAPI matched. Browser isolated preview, keyboard submit, view locking and 390×844 stacking were confirmed. US-14-02 stays open.
- [ ] **E14-08** — Integrate file upload components after E17; prevent draft previews from uploading live data inadvertently.
- [ ] **E14-09** — Implement workflow-state-specific editability and action availability from backend policy; do not trust disabled UI for security.
- [x] **E14-10** — Implement multiple forms per entity and configured form selection per action/view. Evidence: entities can store multiple forms and draft action/view selection. Publish freezes `formSelections`; selected runtime uses the configured form. View bindings persist in draft and publish rejects them until views exist. Verified: `check.sh` exit 0, Pytest 468 passed, Vitest 86 passed, OpenAPI matched. Browser create/edit/view selection, mode preview, and 390×844 stacking were confirmed. US-14-03 stays open.
- [x] **E14-11** — Build basic property editor and synthetic-data preview; keep drag-and-drop, undo/redo and advanced layout for V1. Evidence: the Studio designer edits draft form name, modes and layout properties and previews synthetic samples without writing live records. Drag-and-drop, undo/redo and advanced layout remain V1. Verified: `check.sh` exit 0, Pytest 469 passed, Vitest 87 passed, OpenAPI matched. Browser property edits, synthetic preview, keyboard-unrelated click submit and 390×844 stacking were confirmed. US-14-03 stays open.
- [x] **E14-12** — Handle unsaved changes, stale record version conflicts and submission retries; prevent accidental double submission. Evidence: designer unsaved-change guards, in-flight submit locks, create retry with the same `Idempotency-Key`, and conflict reload blocking. Verified: `check.sh` exit 0, Pytest 469 passed, Vitest 95 passed, OpenAPI matched. Browser unsaved banners, cancel/confirm form switch, synthetic submit, reload persistence and 390×844 stacking were confirmed. US-14-03 stays open.
- [x] **E14-13** — Test rendering, invalid metadata, keyboard navigation, responsive layout, error display and raw API bypass attempts. Evidence: form unit and API tests cover rendering, invalid metadata, keyboard submit, stacked columns, error display, CSRF, employee draft denials and hidden/read-only raw writes. Verified: `check.sh` exit 0, Pytest 469 passed, Vitest 99 passed, OpenAPI matched. Browser keyboard, error, 390×844 stacking and raw API denials were confirmed.

## E15 — View builder, application runtime and data grids

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E08, E12, E14 · **Source:** §9, §19.

**Acceptance / definition of done:** Authorized users can navigate published apps and complete CRUD using configurable views with no hardcoded entity screens.

- [x] **E15-01** — Define view metadata schema for entity, columns, labels, sort, filters, available actions and form references.
- [x] **E15-02** — Implement runtime application launcher and navigation from published configuration only.
- [x] **E15-03** — Implement generic record grid, details page and create/edit routes; include loading, empty, forbidden and error states.
- [x] **E15-04** — Implement server-side pagination, sorting, filtering, search and reset with URL/state behavior defined.
- [x] **E15-05** — Implement configurable columns and visibility, type-aware formatting and authorized lookup labels.
- [x] **E15-06** — Implement permitted row actions and selections; define and cap bulk operations with per-record authorization and result reporting.
- [x] **E15-07** — Implement saved filtered views and ownership/access policy; validate stale field references after schema change.
- [x] **E15-08** — Integrate permission-aware export actions from E18; keep server as final authority.
- [x] **E15-09** — Build assisted view configuration editor and preview against published/draft-safe context. Evidence: draft view HTTP and Studio ViewDesigner preview synthetic rows without live records or record access. Draft edits leave published runtime unchanged. Verified: `check.sh` exit 0, Pytest 590, Vitest 137 in 61 files, OpenAPI matched. Browser draft save, published list isolation and 390×844 stacking were confirmed. US-15-03 stays open.
- [x] **E15-10** — Test runtime navigation, no-access states, hidden field leaks, stable pagination, bulk failures, mobile overflow and keyboard usability. Evidence: runtime, query, bulk-delete and UI tests cover navigation, no-access states, hidden-field omission, stable paging, partial bulk failures, mobile overflow wrapping and keyboard sort/select/save. Verified: `check.sh` exit 0, Pytest 591, Vitest 146 in 61 files, OpenAPI matched. Browser navigation, keyboard sort, search, column visibility, unpublished target and 390×844 overflow were confirmed.

- [ ] **GATE-D** — Review all applicable acceptance criteria, attach evidence, document unresolved blockers and approve this stage before dependent production rollout.

---

# Stage E — Workflow, files, portability and durable jobs

**Indicative timing:** Weeks 20–33 (illustrative). **Exit:** End-to-end approval lifecycle works, supporting services are permission-safe and failures recoverable.

## E16 — Workflow definitions, approval engine and task inbox

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E07, E08, E10, E13, E15 · **Source:** §11, §17, §19, vertical slice.

**Acceptance / definition of done:** Purchase requests follow metadata-defined state/approval transitions atomically and idempotently; active instances remain version-pinned.

- [ ] **E16-01** — Define workflow definitions, immutable versions, states, transitions, guards, assignments and terminal state semantics.
- [ ] **E16-02** — Define initial state, allowed submit/approve/reject/request-changes/resubmit/cancel behavior and editable fields per state.
- [ ] **E16-03** — Implement workflow validation: unique states/transitions, valid references, reachability, terminal paths and intentional loops.
- [ ] **E16-04** — Define separation of duties, self-approval policy, required comments and approved-record edit/reapproval policy.
- [ ] **E16-05** — Create workflow_instances, tasks and events with tenant/record references and pinned workflow/rule versions.
- [ ] **E16-06** — Implement canonical transition service shared by record transition and task completion APIs.
- [ ] **E16-07** — Resolve user/role approvers against current tenant membership, permissions and configured assignment rules; prevent self-approval unless explicitly allowed.
- [ ] **E16-08** — Implement sequential approval and configurable amount threshold (> ₹50,000 routes to finance; exactly ₹50,000 does not).
- [ ] **E16-09** — Implement conditional transitions with deterministic precedence and explicit behavior when none/multiple guards match.
- [ ] **E16-10** — Use database transactions and row/optimistic locks for atomic record state, task completion, audit and outbox creation.
- [ ] **E16-11** — Implement idempotency/replay-safe transition requests and stale-task conflict handling; ensure double click creates no duplicate event.
- [ ] **E16-12** — Implement task inbox, my pending tasks, approval form/actions, comments and record status/history view.
- [ ] **E16-13** — Implement rejection, request changes, resubmission and withdrawal; cancel or recreate pending tasks according to explicit lifecycle policy.
- [ ] **E16-14** — Implement missing/deactivated approver exception queue with authorized manual reassignment and audit.
- [ ] **E16-15** — Implement controlled administrative override requiring authorization, reason and audit; expose no silent bypass.
- [ ] **E16-16** — Implement approved-record modification checks and reapproval when configured; test rule/data changes during active process.
- [ ] **E16-17** — Build assisted state/transition configuration UI (lists/forms); defer visual graph editor.
- [ ] **E16-18** — Run workflow unit, integration, concurrency and end-to-end tests including all branches, invalid transitions and version pinning.

## E17 — Files and attachment lifecycle

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E06, E07, E10 · **Source:** §7, §13, §17.

**Acceptance / definition of done:** Private tenant-scoped files are accessible only to authorized users; unsafe or oversize uploads are rejected.

- [x] **E17-01** — Create file and record_attachment metadata with tenant, uploader, classification, size, checksum, status and retention fields.
- [x] **E17-02** — Configure private S3-compatible storage and separate environments; prohibit public bucket access.
- [x] **E17-03** — Implement authorized upload initiation, file size/count quotas, extension/MIME/content validation and safe generated object keys.
- [x] **E17-04** — Implement upload finalization with object existence/size verification; prevent attachment of another tenant's objects.
- [x] **E17-05** — Implement quarantine and malware scanning before release to other users; define scanning failure policy.
- [x] **E17-06** — Implement attachment linking/unlinking with entity/record/field permissions and audit; handle records deleted during upload.
- [x] **E17-07** — Implement authorized download endpoint with short-lived signed URLs or controlled streaming; define revocation/exposure window.
- [x] **E17-08** — Ensure images and downloadable content cannot execute as application origin; set safe content type/disposition.
- [x] **E17-09** — Implement abandoned upload cleanup, deletion retention, orphan reconciliation and quota accounting.
- [x] **E17-10** — Test unauthorized direct object access, forged file IDs, oversize upload, malicious content, scan failure and cleanup.

## E18 — Import, export and data portability

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E07, E10, E12, E17 · **Source:** §9, §17, §1  
9, §20.

**Acceptance / definition of done:** Users can migrate spreadsheets with preview and row errors; exports contain only authorized data and safe cells.

- [x] **E18-01** — Define supported CSV/XLSX formats, size/row caps, encodings, column mapping and timezone/decimal parsing rules.
- [x] **E18-02** — Implement import upload and preview without committing records; map headers to stable field IDs.
- [x] **E18-03** — Validate each row through the same server record/permission service; report row/column errors and duplicate candidates.
- [x] **E18-04** — Define create versus upsert policy, matching key, all-or-nothing versus partial mode and retry/idempotency behavior.
- [x] **E18-05** — Implement import job persistence, progress, cancellation and bounded batches; apply tenant context on every batch. Evidence: import commit stores a durable tenant-scoped job, processes bounded batches with tenant context, and supports progress plus cancellation. Failed or cancelled jobs compensate created records. Verified: `check.sh` exit 0, Pytest 546 passed, Vitest 103 passed, OpenAPI matched. US-18-02 stays open.
- [x] **E18-06** — Generate downloadable import error report; sanitize spreadsheet cells in errors as well as exported records. Evidence: actor-owned CSV error reports list row errors and duplicates and neutralize formula prefixes. Verified: `check.sh` exit 0, Pytest 546 passed, Vitest 103 passed, OpenAPI matched.
- [x] **E18-07** — Implement export selected/filtered/all permitted records using query service and field masks; cap or queue large exports. Evidence: authorized CSV export of selected, filtered or all permitted records uses query scope and field masks and caps large results. Verified: `check.sh` exit 0, Pytest 550 passed, Vitest 103 passed, OpenAPI matched. US-18-03 stays open.
- [x] **E18-08** — Neutralize spreadsheet formula injection for dangerous cell prefixes; preserve documented data format where possible. Evidence: export and shared sanitizer neutralize formula prefixes and preserve documented numeric signs. Verified: `check.sh` exit 0, Pytest 551 passed, Vitest 104 passed, OpenAPI matched. US-18-03 stays open.
- [x] **E18-09** — Protect export artifacts with authorization, expiry, audit and automatic cleanup. Evidence: actor-owned export artifacts expire, reauthorize on download and are cleaned automatically. Verified: `check.sh` exit 0, Pytest 555 passed, Vitest 104 passed, OpenAPI matched. US-18-03 stays open.
- [x] **E18-10** — Implement organization data export for authorized owner with documented scope, sensitive field treatment, attachments and versions. Evidence: owner organization export returns masked records, schema versions, file metadata and attachments only for current grants. Verified: `check.sh` exit 0, Pytest 557 passed, Vitest 104 passed, OpenAPI matched. US-18-03 stays open.
- [x] **E18-11** — Test invalid rows, duplicates, partial failure, retry, permission changes during export, cross-tenant IDs and formula injection. Evidence: import/export suite covers those cases. Verified: `check.sh` exit 0, Pytest 561 passed, Vitest 104 passed, OpenAPI matched.

## E19 — Durable events, notifications and background processing

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E06, E07, E10, E16 · **Source:** §12–15, §17, §20.

**Acceptance / definition of done:** A committed business transition survives worker/email failure; retry cannot duplicate the underlying business state.

- [ ] **E19-01** — Define event envelope with event ID, type, tenant, actor, version, correlation ID and minimal non-sensitive payload.
- [ ] **E19-02** — Implement transactional outbox for business writes/transitions that require asynchronous side effects.
- [ ] **E19-03** — Implement durable dispatcher and worker (Celery/Redis or documented alternative); configure acknowledgements and retry semantics.
- [ ] **E19-04** — Validate explicit tenant context and authorization assumptions at job entry; do not reuse stale HTTP/session context.
- [ ] **E19-05** — Implement deduplication/idempotency keys per event/action; document exactly-once limits for external providers.
- [ ] **E19-06** — Implement backoff, attempt limits, timeouts, dead-letter/failed-job state and authorized manual replay.
- [ ] **E19-07** — Implement in-app notifications and email templates for submit, assignment, approval/rejection and exceptions.
- [ ] **E19-08** — Implement notification inbox/read status and delivery logs; keep sensitive data out of email/logs by default.
- [ ] **E19-09** — Implement simple supported workflow side effects and scheduler if required by pilot; enforce per-tenant execution limits.
- [ ] **E19-10** — Handle membership revocation between event and delivery; prevent private content from reaching former members.
- [ ] **E19-11** — Test crashes before/after commit, duplicate delivery, worker restart, provider failure, retry exhaustion and tenant-context leakage.

- [ ] **GATE-E** — Review all applicable acceptance criteria, attach evidence, document unresolved blockers and approve this stage before dependent production rollout.

---

# Stage F — Production governance and pilot readiness

**Indicative timing:** Weeks 28–39 (overlap). **Exit:** Security, recovery, commercial, privacy and template readiness gates satisfied for real data.

## E20 — Security hardening and operational controls

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E05–E19 as applicable; start threat modelling in E03 · **Source:** §13, §20, §28–30.

**Acceptance / definition of done:** Real-data security gate: applicable controls verified, no unresolved critical/high risk without explicit qualified risk decision (critical isolation failures always block).

- [ ] **E20-01** — Review threat model against every implemented API, background job, file path, cache, report, export and admin operation.
- [ ] **E20-02** — Verify tenant-aware DB constraints/RLS, restricted runtime DB role, migration separation and connection-pool safety.
- [ ] **E20-03** — Verify object-, record-, field- and action-level authorization and default-deny on all routes, including error paths.
- [ ] **E20-04** — Configure TLS, secure cookies, CSRF/CORS allowlists, security headers and session protections.
- [ ] **E20-05** — Validate parameterized SQL, safe HTML output, strict input validation and bounded expression/query execution.
- [ ] **E20-06** — Enforce login, API, import/export, upload and job rate/size/time limits; protect against noisy tenants.
- [ ] **E20-07** — Verify MFA and secret access for privileged users; protect keys, rotate credentials and document emergency revocation.
- [ ] **E20-08** — Configure least-privilege DB/storage/CI credentials; separate staging/production secrets and restrict network access.
- [ ] **E20-09** — Review upload malware checks, signed URL lifetime, private storage and safe content rendering.
- [ ] **E20-10** — Redact PII/secrets from logs/errors/telemetry; review retention and role access to audit history.
- [ ] **E20-11** — Implement dependency/secret scans, patch triage and release security checklist; record software bill of materials/licenses as needed.
- [ ] **E20-12** — Verify audited support access, administrator override and break-glass procedure; test unauthorized use.
- [ ] **E20-13** — Map applicable OWASP ASVS Level 2 requirements to tests/evidence; record exclusions and reasons.
- [ ] **E20-14** — Perform manual security testing and seek independent review before broad production rollout; document residual risks and fixes.

## E21 — Pilot template and end-to-end vertical slice

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E08–E19 as applicable · **Source:** §21, §24, §31, Vertical slice acceptance criteria.

**Acceptance / definition of done:** One purchase-request solution operates end-to-end purely from metadata with two isolated tenants and repeatable installation.

- [ ] **E21-01** — Define versioned Purchase Request template with entities, fields, form layouts, views, navigation, roles and workflow configuration.
- [ ] **E21-02** — Configure request number, requester, department, item, quantity, estimated amount, needed date, attachments and status using generic fields.
- [ ] **E21-03** — Configure manager approval and conditional finance branch using the shared rule/transition engine; set amount threshold as metadata, not engine code.
- [ ] **E21-04** — Seed synthetic employees, managers and finance users for two organizations; configure assignments and permissions.
- [ ] **E21-05** — Install the template into an isolated test tenant; validate references and create published snapshot without hand-written purchase-specific endpoint.
- [ ] **E21-06** — Submit valid/invalid requests through generated form; verify unauthorized fields and cross-tenant submissions are blocked.
- [ ] **E21-07** — Complete both amount branches, rejection, request changes/resubmit and cancellation; inspect task history and final audit log.
- [ ] **E21-08** — Repeat concurrent/replayed approval and stale edit scenarios; verify atomic state and no duplicate side effects.
- [ ] **E21-09** — Create a new unpublished draft and confirm existing runtime and workflow instances are unchanged.
- [ ] **E21-10** — Document installation/configuration steps, seed data, demo script and screenshots/logs; run repeatable Playwright and backend tests.
- [ ] **E21-11** — Review code for hidden purchase-specific conditions in shared engine; extract generic capabilities if needed.
- [ ] **E21-12** — Get pilot user's feedback against PRD; freeze supported process and avoid expanding into a full procurement suite.

## E22 — Subscription, entitlements, usage and billing

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E06, E07, E19, E21 scope · **Source:** §22–23, §17, §20, §24.

**Acceptance / definition of done:** Entitlements enforced on server; payment and expiry lifecycle is safe, with duplicate webhook tests if payment gateway is enabled.

- [ ] **E22-01** — Define pilot commercial agreement and manual invoicing path; decide when automated payment integration becomes mandatory.
- [ ] **E22-02** — Model plans, subscriptions, invoices, payment events and usage counters with tenant ownership and versioned price/limit definitions.
- [ ] **E22-03** — Implement trial/pilot, active, grace, read-only, suspended and cancelled states; document access/export and retention rights.
- [ ] **E22-04** — Implement entitlement service for users, apps, records, storage and job/request quotas; enforce concurrent usage limits transactionally where needed.
- [ ] **E22-05** — Seed proposed Starter/Professional/Business plan configurations; validate storage, usage and support economics before public pricing.
- [ ] **E22-06** — Implement tenant billing/usage UI, owner-only actions and entitlement error messages.
- [ ] **E22-07** — If gateway enabled, use provider-hosted checkout, server-side amount/plan validation and verified signed webhooks; never store card data.
- [ ] **E22-08** — Implement payment event deduplication, out-of-order reconciliation, renewal/cancellation and failed-payment handling.
- [ ] **E22-09** — Implement invoice/receipt workflow, reconciliation and refund/credit procedure with accountant review of tax obligations.
- [ ] **E22-10** — Implement authorized platform-admin adjustments with reason and audit; no unlogged subscription override.
- [ ] **E22-11** — Track gross MRR, implementation fees, infrastructure, payment fees, support time and churn separately.
- [ ] **E22-12** — Test plan downgrade, quota race, expiry, export during grace, duplicate/out-of-order events and unauthorized billing access.

## E23 — Infrastructure, deployment, observability and recovery

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E04, E06, E19; release after E20 · **Source:** §28–30, §20.

**Acceptance / definition of done:** Staging release and actual restore drill demonstrate recovery, access controls and observable failures before customer data.

- [ ] **E23-01** — Choose initial hosting based on verified availability, cost, region, backups and reliability; use free resources only where risk is acceptable.
- [ ] **E23-02** — Provision isolated local/CI/staging/production environments; configure network firewall, DNS, TLS and least-privilege access.
- [ ] **E23-03** — Deploy web/API and PostgreSQL with health checks; add queue/worker and private object storage when required.
- [ ] **E23-04** — Build CI/CD pipeline with automated checks, immutable build artifacts, environment approvals and migration ordering.
- [ ] **E23-05** — Document safe release procedure including backward-compatible database changes, canary/smoke test and rollback/recovery path.
- [ ] **E23-06** — Configure structured logs, metrics and error tracking with tenant-safe identifiers and retention rules.
- [ ] **E23-07** — Monitor API latency/errors, DB/storage capacity, queue age, notification failure, uptime and suspicious access; configure meaningful alerts.
- [ ] **E23-08** — Implement encrypted off-server backups for DB, configuration and objects; document retention and restore access.
- [ ] **E23-09** — Execute restore in isolated environment; verify relational integrity, tenant separation, metadata versions, attachments and workflow history.
- [ ] **E23-10** — Measure actual recovery point/time against 24h RPO/4h RTO targets; remediate gaps and schedule periodic drills.
- [ ] **E23-11** — Define on-call/contact/escalation, incident triage, customer communication and postmortem workflow; avoid unsupported uptime promises.
- [ ] **E23-12** — Estimate monthly operating costs and funding plan; set budget alerts and capacity thresholds.

## E24 — Privacy, legal, support and tenant offboarding

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E02, E06, E17–E23 · **Source:** §13, §20, §29–30.

**Acceptance / definition of done:** Appropriate customer terms/privacy reviewed and retention/export/deletion workflow tested before real-data operation.

- [ ] **E24-01** — Inventory data categories, purposes, retention, storage locations, subprocessors, roles and lawful/contractual obligations with qualified review.
- [ ] **E24-02** — Draft privacy policy, terms, data-processing agreement where applicable and pilot scope/limitations; obtain professional review of applicable Indian DPDP obligations and commencement dates.
- [ ] **E24-03** — Define customer ownership, permissible use, configuration portability, subscription cancellation and data return/deletion terms.
- [ ] **E24-04** — Define data retention schedule for active records, deleted records, audit logs, uploads, job outputs and backups; document exceptions and legal holds if applicable.
- [ ] **E24-05** — Implement verified tenant export and authorized closure/deletion request with safeguards against accidental deletion.
- [ ] **E24-06** — Implement staged purge of tenant records, links, files, caches, jobs, search indexes and provider artifacts; document backup expiry limitations.
- [ ] **E24-07** — Record deletion/export audit and completion evidence without retaining purged personal data unnecessarily.
- [ ] **E24-08** — Document security incident response and customer/regulatory notification decision procedure with qualified review.
- [ ] **E24-09** — Define support channels, response expectations, onboarding/training scope, paid customization policy and bug/feature intake.
- [ ] **E24-10** — Prepare operator runbook for tenant suspension, owner recovery, support access, failed jobs, restore, billing and offboarding.
- [ ] **E24-11** — Review licensing, independent IP provenance and third-party dependency obligations again before release.

- [ ] **GATE-F** — Review all applicable acceptance criteria, attach evidence, document unresolved blockers and approve this stage before dependent production rollout.

---

# Stage G — Verification, paid pilot and stabilization

**Indicative timing:** Weeks 34–56+ (overlap). **Exit:** Passing evidence and pilot outcome; release go/no-go documented.

## E25 — Test matrix, performance and accessibility verification

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E04 onward; final verification after E20–E24 · **Source:** §27–28, §20.

**Acceptance / definition of done:** All applicable mandatory tests pass with reproducible evidence; deferred capabilities explicitly not exposed; no invented test results.

- [ ] **E25-01** — Create QA traceability matrix linking task IDs, source G/T IDs, acceptance criteria and automated/manual evidence.
- [ ] **E25-02** — Define reusable tenant/role/schema/workflow fixtures and deterministic synthetic dataset generation.
- [ ] **E25-03** — Add unit tests for field types, expression evaluator, state machine, unique normalization, permissions and subscription policies.
- [ ] **E25-04** — Add component tests for form runtime, designer inputs, grids, accessibility interactions and errors.
- [ ] **E25-05** — Add API and PostgreSQL integration tests for tenant constraints, RLS, transactions, migration, concurrent writes and file/import/export authorization.
- [ ] **E25-06** — Add property-based tests for invalid/random schemas, rules, query ASTs and workflow graphs; retain seeds for reproducing failures.
- [ ] **E25-07** — Add Playwright journeys for registration, tenant switch, app setup, publish, request/approval, permissions and error recovery.
- [ ] **E25-08** — Run security negative tests and dependency scans; track remediation and verify fixes through regression tests.
- [ ] **E25-09** — Define load profile (concurrency, data distribution, request mix, hardware), seed 100,000 records per test entity and 10–20 synthetic tenants; measure p95 API/grid latency.
- [ ] **E25-10** — Measure normal record API p95 against 500ms and common grid p95 against 1s under documented test load; report failures and tune with query plans.
- [ ] **E25-11** — Test current supported Chrome/Edge/Firefox/Safari targets and mobile viewport widths; document unsupported combinations.
- [ ] **E25-12** — Verify keyboard navigation, focus, labels, contrast, screen-reader semantics and applicable WCAG 2.2 AA criteria; log fixes.
- [ ] **E25-13** — Verify date/time, decimal/currency formatting, tenant timezone and externalized translation keys; include midnight and DST fixtures where relevant.
- [ ] **E25-14** — Run backup/restore, job crash, queue retry and failed deployment recovery exercises with evidence.
- [ ] **E25-15** — Define pass/fail release criteria, severity thresholds, regression cadence and test report template; attach actual logs only after running checks.
- [ ] **E25-16** — Execute and record all applicable source acceptance cases in Appendix B; explicitly block or mark deferred features not shipped.

## E26 — Pilot onboarding, commercial launch and customer feedback

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E01, E21–E25 · **Source:** §21–23, §31–32.

**Acceptance / definition of done:** At least one safely onboarded paying pilot completes a real process; evidence supports a go/no-go decision for broader release.

- [ ] **E26-01** — Agree pilot success criteria, pricing, data scope, support boundaries and responsibilities in writing before onboarding.
- [ ] **E26-02** — Configure tenant and template for first customer; map roles, workflow threshold and existing spreadsheet fields with customer approval.
- [ ] **E26-03** — Import approved customer data only after security/privacy/recovery gates; reconcile counts and sample records against source.
- [ ] **E26-04** — Train requester, manager, finance and administrator using role-specific quick-start materials.
- [ ] **E26-05** — Run pilot UAT covering common, exception and permission scenarios; record customer sign-off or open defects.
- [ ] **E26-06** — Measure baseline versus actual process time, manual steps, errors, usage, support minutes and onboarding time.
- [ ] **E26-07** — Set up privacy-aware product analytics for activation, first completed workflow, active organizations, paid conversion and retention.
- [ ] **E26-08** — Track feedback with severity, affected tenants, reproduction, priority and customer impact; avoid one-off code forks.
- [ ] **E26-09** — Review implementation fee collection, monthly subscription, costs and support burden; revise pricing and scope using actual unit economics.
- [ ] **E26-10** — Seek three pilot commitments and target conversion of two of three to subscription; record actual numbers without assuming success.
- [ ] **E26-11** — Define public launch checklist, demo materials, support coverage, rollback criteria and staged rollout; keep acquisition focused on the validated segment.
- [ ] **E26-12** — Approve commercial release only after mandatory gates and customer evidence; publish release notes and known limitations.

- [ ] **GATE-G** — Review all applicable acceptance criteria, attach evidence, document unresolved blockers and approve this stage before dependent production rollout.

---

# Stage H — Post-MVP expansion

**Indicative timing:** After validated MVP; unscheduled. **Exit:** Each release is demand-driven; advanced features remain off until corresponding controls/tests pass.

## E27 — V1 self-service builders and organization growth

**Priority:** P1 · **Owner:** Founder · **Prerequisites:** Commercial MVP gates; E08–E15 · **Source:** §5–10, §13, §24.

**Acceptance / definition of done:** Customers can configure and publish supported apps independently without weakening security or breaking existing configurations.

- [ ] **E27-01** — Add multiple workspaces, workspace membership, departments and branches with scoped policies.
- [ ] **E27-02** — Implement tenant branding and subdomains with server membership checks and safe routing.
- [ ] **E27-03** — Support custom roles and permission editor with effective-access preview; prevent privilege escalation.
- [ ] **E27-04** — Add drag-and-drop form layout, tabs/accordions, repeatable groups, multistep forms, undo/redo and autosave/draft recovery.
- [ ] **E27-05** — Add dynamic lookup filtering and more advanced relationship types (many-to-many, subtables and rollups) with relational integrity.
- [ ] **E27-06** — Implement formula arithmetic, conditional, string/date functions, computed fields and dependency/cycle detection with decimal-safe results.
- [ ] **E27-07** — Add list, Kanban, calendar and dashboard views; support grid grouping, inline edit, conditional formatting, aggregates and user preferences as justified.
- [ ] **E27-08** — Add visual workflow editor with safe graph serialization, validation, keyboard alternatives and version-aware publishing.
- [ ] **E27-09** — Implement application clone, import/export package and dependency graph; preserve stable references via remapping and validate tenant boundaries.
- [ ] **E27-10** — Implement template configuration portability and upgrade previews; define version/override merge policy, protect customer customizations.
- [ ] **E27-11** — Externalize translations and provide tested English/Malayalam onboarding where demand justifies it.
- [ ] **E27-12** — Build guided onboarding, in-app help, support portal and configuration diagnostics; measure time to first published application.

## E28 — V1 advanced workflows, automation and reporting

**Priority:** P1 · **Owner:** Founder · **Prerequisites:** E16, E19, E27 relevant metadata contracts · **Source:** §10–12, §20, §24.

**Acceptance / definition of done:** Configurable automations and advanced approvals are bounded, auditable and replay-safe; reporting respects all data permissions.

- [ ] **E28-01** — Add parallel approval branches, quorum rules, manager hierarchy resolution and deterministic completion semantics.
- [ ] **E28-02** — Implement delegation/reassignment, reminders, escalation and SLA deadlines with business calendar/timezone rules.
- [ ] **E28-03** — Define versioned automation trigger-condition-action metadata and visual/basic editor with publication validation.
- [ ] **E28-04** — Implement record create/update/field-change, workflow transition, scheduled, expiry, manual and incoming-webhook triggers as supported.
- [ ] **E28-05** — Implement allowlisted actions: notify/email, create/update record, assign task, call authorized webhook and generate report.
- [ ] **E28-06** — Implement dependency/loop detection, event depth caps, execution count/time limits, per-tenant quotas and paused/disabled states.
- [ ] **E28-07** — Implement automation run history, per-action status, retry/replay controls, transactional actions and compensation for partial external failures.
- [ ] **E28-08** — Implement webhook endpoint authentication, signature/timestamp verification, replay protection, secret rotation, delivery log and retry.
- [ ] **E28-09** — Implement SSRF-safe outbound requests with destination allowlist, DNS/IP checks, redirects policy, timeouts and egress controls.
- [ ] **E28-10** — Add integration connections with encrypted secrets and narrowly scoped access; test revocation and secret redaction.
- [ ] **E28-11** — Implement dashboard/report builder for authorized counts, grouping and filters; block hidden-field inference through aggregates.
- [ ] **E28-12** — Create Expense Approvals and Document Tracker templates on same engine; measure reuse and standard setup time.
- [ ] **E28-13** — Run T25 recursion and webhook/partial-execution/parallel-approval tests before exposing new automation.

## E29 — V2 connected Business OS

**Priority:** P2 · **Owner:** Founder · **Prerequisites:** E27–E28 and validated demand · **Source:** §5–12, §24, §21.

**Acceptance / definition of done:** Cross-application data, advanced views and integrations are introduced only when real customer use cases justify them.

- [ ] **E29-01** — Implement cross-application entity sharing and references with explicit ownership, permissions and dependency impact analysis.
- [ ] **E29-02** — Add cross-application and sub-workflow orchestration with version compatibility and failure handling.
- [ ] **E29-03** — Add public forms and external customer/vendor portals with scoped identity, consent, anti-abuse controls and safe file upload.
- [ ] **E29-04** — Add rich text, structured JSON, signature, address/location and API-backed/QR/barcode fields where required; review security/privacy per field type.
- [ ] **E29-05** — Add gallery, timeline and Gantt views, advanced reporting and workload-specific indexing or projections.
- [ ] **E29-06** — Implement custom domains with verified ownership, TLS and tenant resolution; prevent domain takeover.
- [ ] **E29-07** — Extend CRM, HR, inventory and other business templates incrementally; keep generic engine logic separate from template metadata.
- [ ] **E29-08** — Expand API keys, integrations, webhooks, usage pricing and portability with documented quotas and support policy.
- [ ] **E29-09** — Validate cross-application permission propagation, query performance and migration/rollback under larger customer workloads.

## E30 — V3 enterprise and ecosystem capabilities

**Priority:** P3 · **Owner:** Founder · **Prerequisites:** E29 and demonstrated enterprise demand · **Source:** §5–12, §24.

**Acceptance / definition of done:** Enterprise capabilities have a business case, security review, support capacity and independently defined acceptance tests.

- [ ] **E30-01** — Implement enterprise SAML/OIDC SSO with tenant binding, identity lifecycle, account recovery and tested configuration.
- [ ] **E30-02** — Design stronger governance, environment promotion, approval controls, custom audit retention and enterprise reporting.
- [ ] **E30-03** — Implement dedicated infrastructure/isolation options only with measurable customer requirement and supported operations model.
- [ ] **E30-04** — Add advanced BPMN/orchestration features only after documenting required semantics; avoid replacing proven state-machine runtime without migration plan.
- [ ] **E30-05** — Implement custom page builder, pivot views, extension/component SDK and permissioned sandbox model; no unrestricted customer code execution.
- [ ] **E30-06** — Design template marketplace with versioning, publisher trust, licensing, moderation, dependency checks and upgrade policy.
- [ ] **E30-07** — Define partner implementation model, commercial agreements, security requirements and support processes.
- [ ] **E30-08** — Review contractual SLAs, disaster recovery, independent security assessments and scaling costs before enterprise sales.

- [ ] **GATE-H** — Review all applicable acceptance criteria, attach evidence, document unresolved blockers and approve this stage before dependent production rollout.

---

# Appendix A — Source gap closure register

All 50 gaps from source §20 are reproduced and mapped to responsible epics. Owner = Founder by default; status = Open; evidence is required to close. P0 = release-blocking for the relevant enabled scope; P1 = growth-release blocking. Severity is a proposed triage level, not measured risk. For deferred functionality, keep the capability disabled and record the release gate.

| Gap | Source problem | Source mitigation | Source priority / target | Proposed severity | Closure epics | Required evidence | Status |
|---|---|---|---|---|---|---|---|
| G01 | Cross-tenant data leakage | Tenant context, scoped queries and RLS | P0 / Commercial MVP | Critical | E06/E07/E20/E25 | T01–T03, T13, T21; RLS and cache isolation tests | Open |
| G02 | Uncontrolled schema changes | Versioned schemas and migration plans | P0 / Commercial MVP | High | E08/E11 | Migration dry-run, interrupted migration and publication tests | Open |
| G03 | Broken field dependencies | Immutable field IDs and dependency tracking | P0 / Commercial MVP | High | E09/E11 | T11–T12; dependency scan | Open |
| G04 | Published app changes unexpectedly | Draft/publish separation | P0 / Commercial MVP | High | E08/E21 | T23; draft/publish E2E | Open |
| G05 | Dynamic field validation bypass | Authoritative backend validation | P0 / Commercial MVP | High | E10/E13/E14 | T04, T10, T24; direct API negatives | Open |
| G06 | Concurrent record changes | Optimistic concurrency | P0 / Commercial MVP | High | E10 | T14; parallel update test | Open |
| G07 | Duplicate approvals | Atomic transitions and idempotency | P0 / Commercial MVP | High | E16 | T06–T07; atomic event assertions | Open |
| G08 | Workflow changes during execution | Workflow version pinning | P0 / Commercial MVP | High | E11/E16 | T09; version pinning regression | Open |
| G09 | Missing approvers | Exception handling and reassignment | P0 / Commercial MVP | High | E16 | T28; no-eligible-approver test | Open |
| G10 | Unauthorized field access | Read/write permission enforcement | P0 / Commercial MVP | Critical | E07/E12/E18 | T04, T20–T21; filter/export leakage tests | Open |
| G11 | Invalid relationship references | Tenant-aware relational constraints | P0 / Commercial MVP | Critical | E09/E10 | T13; tenant-aware FK test | Open |
| G12 | Record uniqueness race | Transactional database enforcement | P0 / Commercial MVP | High | E10 | T05; concurrent uniqueness test | Open |
| G13 | Insecure file downloads | Permission checks and signed URLs | P0 / Commercial MVP | Critical | E17 | T03; private storage/signed URL tests | Open |
| G14 | Sensitive data in application logs | Redaction and restricted logging | P0 / Commercial MVP | High | E07/E20/E23 | Redacted error/log/audit review | Open |
| G15 | No historical change tracking | Audit trail and record revisions | P0 / Commercial MVP | High | E07/E10/E16 | Record revision and protected audit tests | Open |
| G16 | Backup exists but cannot restore | Scheduled recovery verification | P0 / Commercial MVP | High | E23/E25 | T22; restore drill with timing and integrity evidence | Open |
| G17 | Broken or partial imports | Preview, validation and error reports | P0 / Commercial MVP | High | E18 | T15; partial import/retry report | Open |
| G18 | Spreadsheet formula injection | Sanitize exports | P0 / Commercial MVP | High | E18 | T16; malicious cell fixture | Open |
| G19 | Poor query performance | Query limits and selective indexes | P0 / Commercial MVP | High | E12/E25 | Benchmark report with query plans and p95 | Open |
| G20 | Billing event duplication | Verified, idempotent payment processing | P0 / Commercial MVP | High | E22 | T29; gateway reconciliation (when enabled) | Open |
| G21 | Expired subscriptions mishandle data | Grace period and export policy | P0 / Commercial MVP | High | E22/E24 | T19; access/export during grace | Open |
| G22 | Tenant deletion leaves data behind | Defined purge and retention process | P0 / Commercial MVP | High | E24 | Tenant closure/purge reconciliation and backup policy | Open |
| G23 | Notification delivery failure | Queue, retries and delivery logs | P0 / Commercial MVP | High | E19 | T17–T18; retries and failed-job log | Open |
| G24 | Timezone inconsistencies | UTC timestamps and tenant timezone | P0 / Commercial MVP | High | E09/E10/E13/E25 | Date-only/UTC/timezone boundary tests | Open |
| G25 | Automation loops | Event depth and execution limits | P1 / V1/V2 before enablement | High | E28 | T25; loop depth and execution cap | Open |
| G26 | Webhook replay | Signatures and replay protection | P1 / V1/V2 before enablement | High | E28 | Signature, timestamp and replay tests | Open |
| G27 | Uncontrolled resource consumption | Tenant quotas and throttling | P1 / Basic limits MVP; advanced quotas V1 | High | E20/E22/E28 | T30; load/rate/quota and noisy tenant tests | Open |
| G28 | Cross-application dependencies | Dependency graph and impact analysis | P1 / V1/V2 before enablement | Medium | E27/E29 | Cross-application dependency/permission tests | Open |
| G29 | Template upgrade breaks customization | Versioning and explicit upgrade policy | P1 / V1/V2 before enablement | Medium | E27 | Template upgrade dry-run and customized app regression | Open |
| G30 | No configuration portability | Application package export/import | P1 / V1/V2 before enablement | Medium | E27 | Package export/import round-trip and invalid reference test | Open |
| G31 | Builder modifies live customer data | Preview and draft isolation | P0 / Commercial MVP | High | E08/E14/E21 | T23; preview isolation test | Open |
| G32 | Cross-tenant cache leakage | Tenant-aware cache keys | P0 / Commercial MVP | Critical | E06/E07/E20 | Two-tenant cache and connection reuse test | Open |
| G33 | Privileged support misuse | Restricted and audited support access | P0 / Commercial MVP | High | E07/E20/E24 | Audited support access and denial test | Open |
| G34 | No incident response process | Documented recovery and escalation | P0 / Commercial MVP | High | E23/E24 | Incident tabletop, runbook and recovery evidence | Open |
| G35 | Product becomes too complicated | Templates and guided onboarding | P0 / Commercial MVP | High | E01/E21/E26/E27 | Observed setup usability and onboarding feedback | Open |
| G36 | Customers will not pay | Paid pilot validation | P0 / Commercial MVP | High | E01/E26 | Written paid pilot and actual conversion records | Open |
| G37 | Founder cannot support customers | Scope limits and support processes | P0 / Commercial MVP | High | E22/E24/E26 | Support policy, hours/customer and intake records | Open |
| G38 | Unprofitable subscription pricing | Usage metering and cost tracking | P0 / Commercial MVP | High | E22/E26 | Actual unit economics, usage and pricing review | Open |
| G39 | Employer IP conflict | Independent development and licensing review | P0 / Commercial MVP | High | E02/E24 | Employment/IP and license review evidence | Open |
| G40 | Customer privacy obligations | Privacy controls and agreements | P0 / Commercial MVP | High | E24 | Reviewed terms/privacy, data inventory and retention test | Open |
| G41 | Dependency vulnerabilities | Automated scanning and patching | P0 / Commercial MVP | High | E04/E20 | Dependency scan, patch and retest evidence | Open |
| G42 | Jobs lose tenant context | Explicit, validated tenant context | P0 / Commercial MVP | Critical | E06/E19 | T18; job tenant-context isolation test | Open |
| G43 | Unsafe schema rollback | Compatibility checks and recovery plan | P0 / Commercial MVP | High | E11/E23 | Migration failure and restore/compatibility drill | Open |
| G44 | Automation partially changes data | Transactions and compensating actions | P1 / V1/V2 before enablement | High | E28 | Partial action failure, retry and compensation tests | Open |
| G45 | Accidental record deletion | Recycle bin and controlled recovery | P0 / Commercial MVP | High | E10 | Recycle bin restore and uniqueness/relationship conflict tests | Open |
| G46 | Inaccessible mobile interface | Responsive and accessibility testing | P0 / Commercial MVP | High | E14/E15/E25 | Mobile and WCAG verification report | Open |
| G47 | Lack of regional language support | Externalized translations | P1 / V1/V2 before enablement | Medium | E25/E27 | Externalized text and reviewed locale coverage | Open |
| G48 | Permission revocation delayed | Cache invalidation and session controls | P0 / Commercial MVP | Critical | E05/E07 | T20; cache/session revocation test | Open |
| G49 | No useful default applications | Installable templates | P0 / Commercial MVP | High | E21/E28 | Repeatable purchase install; later two template installs | Open |
| G50 | No product usage visibility | Activation and retention analytics | P0 / Commercial MVP | High | E26 | Privacy-aware activation/retention dashboard or report | Open |

**Closure rule:** attach PR/test/report or review evidence, record reviewer and date, then update status. Do not close a gap merely because its implementation task is checked. G20 applies before automated payment enablement; manual billing requires separate reconciliation controls. G27 basic limits are mandatory before any pilot despite its source P1 classification.

---

# Appendix B — Mandatory acceptance test checklist

Source §27 test cases are preserved by ID. For every test, record environment, commit, fixture/seed, actual result, pass/fail, evidence and defect ID. T25 is deferred until general automation is exposed; T29 is deferred only while payment webhook endpoints remain disabled. All other applicable cases are release gates for the enabled commercial scope. These are unexecuted test specifications.

- [ ] **T01 — Tenant A requests Tenant B record.** Setup/action: Two tenant fixtures; authenticated A fetches B by ID. Expected: Access denied. Implementation: E06/E07.
- [ ] **T02 — Tenant A searches Tenant B data.** Setup/action: Seed same searchable value across A/B; query A and inspect results/counts. Expected: No records returned. Implementation: E06/E12.
- [x] **T03 — Unauthorized file request.** Setup/action: Private object attached to B; attempt metadata and download as A. Expected: Access denied. Implementation: E17. Evidence: `files/test_lifecycle.py` attaches a Tenant B file; Tenant A metadata and download return 404. Anonymous object reads return 403. Guessed IDs return 404.
- [ ] **T04 — Submit hidden restricted field.** Setup/action: Raw PATCH/create sends restricted field; assert no write. Expected: Rejected. Implementation: E07/E10/E14.
- [ ] **T05 — Concurrent duplicate unique value.** Setup/action: Two concurrent transactions create same normalized unique value. Expected: Only one succeeds. Implementation: E10.
- [ ] **T06 — Simultaneous approvals.** Setup/action: Two concurrent authorized approval requests; count state/events/tasks. Expected: One valid transition. Implementation: E16.
- [ ] **T07 — Repeated approval API request.** Setup/action: Replay identical idempotency key; compare stored effects. Expected: No duplicate effects. Implementation: E16.
- [ ] **T08 — Invalid workflow state.** Setup/action: Publish definition with unreachable or invalid state references. Expected: Publication blocked. Implementation: E16.
- [ ] **T09 — Active workflow edited.** Setup/action: Start version 1; publish version 2; complete original task. Expected: Existing instance unaffected. Implementation: E11/E16.
- [ ] **T10 — Required field omitted.** Setup/action: Omit required field in direct API; assert validation and no row. Expected: Validation error. Implementation: E10/E13.
- [ ] **T11 — Field renamed.** Setup/action: Rename field label; read old record and evaluate old references. Expected: Historical data preserved. Implementation: E09/E11.
- [ ] **T12 — Referenced field deleted.** Setup/action: Attempt delete/archive of field referenced by rule/form. Expected: Dependency protection applied. Implementation: E11.
- [ ] **T13 — Cross-tenant lookup.** Setup/action: A links record in B; assert API rejection and DB constraint. Expected: Rejected. Implementation: E10.
- [ ] **T14 — Stale record version update.** Setup/action: Update same record with old version after newer commit. Expected: Conflict response. Implementation: E10.
- [ ] **T15 — Invalid spreadsheet import.** Setup/action: Import mixed valid/invalid rows; inspect preview and error report. Expected: Error report generated. Implementation: E18.
- [ ] **T16 — Malicious spreadsheet formula in export.** Setup/action: Export text with formula-like prefix; verify safe spreadsheet cell. Expected: Formula neutralized. Implementation: E18.
- [ ] **T17 — Notification delivery fails.** Setup/action: Force notification provider failure after transition commit; retry. Expected: Retry without duplicate transition. Implementation: E19.
- [ ] **T18 — Worker restarts during job.** Setup/action: Stop/restart worker mid-job; check recovery and duplicate effects. Expected: Recoverable execution. Implementation: E19.
- [ ] **T19 — Subscription expires.** Setup/action: Advance subscription into expiry/grace; exercise writes/read/export. Expected: Defined grace/read-only policy. Implementation: E22.
- [ ] **T20 — User permission revoked.** Setup/action: Revoke membership/role in active session; repeat protected calls. Expected: Subsequent unauthorized access blocked. Implementation: E05/E07.
- [ ] **T21 — Organization data export.** Setup/action: Export A with mixed tenant and restricted field fixtures; inspect payload. Expected: Only authorized tenant data. Implementation: E18/E24.
- [ ] **T22 — Backup restored.** Setup/action: Restore DB/objects into isolated environment; reconcile integrity and RPO/RTO. Expected: Verified data integrity. Implementation: E23.
- [ ] **T23 — Unpublished configuration accessed.** Setup/action: Attempt runtime access to new unpublished version and preview writes. Expected: Production access blocked. Implementation: E08/E14.
- [ ] **T24 — Invalid expression.** Setup/action: Send invalid expression/type/operator/depth; assert safe rejection. Expected: Safely rejected. Implementation: E13.
- [ ] **T25 — Recursive automation.** Setup/action: Create automation triggering itself; verify capped execution and failure log. Expected: Execution limit enforced. Implementation: E28.
- [x] **T26 — Oversized file upload.** Setup/action: Attempt upload over configured size limit; verify no usable object. Expected: Rejected. Implementation: E17. Evidence: oversize initiation returns 400 and creates no file row. Finalize rejects a stored size mismatch.
- [ ] **T27 — Approved record modified.** Setup/action: PATCH approved record with configured reapproval/lock policy. Expected: Workflow policy enforced. Implementation: E16.
- [ ] **T28 — Approver deactivated.** Setup/action: Deactivate assigned approver; try completion; check exception and reassignment. Expected: Exception policy applied. Implementation: E16.
- [ ] **T29 — Duplicate payment webhook.** Setup/action: Replay signed payment webhook/event ID; verify one subscription effect. Expected: Subscription updated once. Implementation: E22.
- [ ] **T30 — Tenant quota exceeded.** Setup/action: Exceed tenant quota including parallel creates; verify bounded rejection. Expected: Controlled rejection without data loss. Implementation: E20/E22.

## Additional verification scenarios (derived from source gaps and implementation details)

- [ ] **X01 — RLS connection reuse.** Run sequential A/B requests on pooled connection; verify tenant context reset and restricted role cannot bypass RLS.
- [ ] **X02 — Builder vs production data.** Grant configuration-only access; verify schema edits are allowed but records, values, export and attachment content are denied.
- [ ] **X03 — Indirect field disclosure.** Filter, sort, group, count or calculate with restricted field; verify policy prevents inference.
- [ ] **X04 — Schema migration dry run.** Introduce incompatible type/required field; validate error list and block publication until migration succeeds.
- [ ] **X05 — Migration failure/recovery.** Interrupt migration after partial work; resume or recover without publishing inconsistent schema.
- [ ] **X06 — Deleted option history.** Remove dropdown option from new version; old record remains readable with historical value.
- [ ] **X07 — Recycle bin restore.** Delete a record then occupy its unique key; restore must fail safely or resolve per policy.
- [ ] **X08 — Lookup delete/cycle.** Delete referenced target and create disallowed circular link; verify configured constraints.
- [ ] **X09 — Amount boundary.** Run 49,999.99 / 50,000 / 50,000.01 INR; only last requires finance step.
- [ ] **X10 — Workflow full lifecycle.** Exercise request changes, reject/resubmit, withdraw and self-approval denial; ensure pending tasks cleaned up.
- [ ] **X11 — No approver.** Configure role without eligible members; exception queue, no silent approval.
- [ ] **X12 — Outbox crash windows.** Crash before commit and after commit before dispatch; only committed events deliver, duplicate effects controlled.
- [ ] **X13 — Date and decimal semantics.** Test UTC midnight, date-only display, tenant timezone, null and precision; no floating point drift in authoritative calculations.
- [ ] **X14 — Session and CSRF.** Attempt revoked session, invalid CSRF and replayed password-reset token; reject.
- [ ] **X15 — Support access.** Attempt admin data read without explicit scoped grant; deny and audit appropriate events.
- [x] **X16 — File lifecycle.** Attempt forged file ID, scan failure, expired signed link and orphan cleanup; enforce private access.
- [ ] **X17 — Offboarding.** Close test tenant; verify export authorization and purge across active storage, jobs, caches and retention policy.
- [ ] **X18 — Performance.** Record 100k-per-entity workload, tenant/concurrency mix and p95; compare to stated targets.
- [ ] **X19 — Accessibility/browser/mobile.** Verify keyboard/focus/error semantics, screen-reader labels, responsive layouts and supported browser matrix.
- [ ] **X20 — Webhook and SSRF (V1).** Verify stale/replayed signatures, private-IP destination, redirect and DNS rebinding protection; no unauthorized outbound requests.
- [ ] **X21 — Template package (V1).** Export/import configuration, remap IDs, preserve customizations and reject foreign-tenant references.
- [ ] **X22 — Automation partial execution (V1).** Fail second action after first commits; replay or compensate without duplicate irreversible side effect.
- [ ] **X23 — Backup recovery.** Compare restored DB/object manifest, schema/workflow versions, tenant authorization and actual RPO/RTO.
- [ ] **X24 — Billing downgrade.** Downgrade below existing usage, verify defined read/write limits and data preservation.
- [ ] **X25 — Logging.** Trigger validation/authentication/worker errors containing synthetic secrets; verify logs and telemetry are redacted.

---

# Appendix C — Definition of done and sign-off records

## Per-task checklist (apply in issue/PR, not extra counted implementation tasks)

- [ ] Acceptance criteria satisfied; exclusions documented.
- [ ] Code/configuration follows architecture and license/IP rules; no secrets or production customer data in commits.
- [ ] Server-side authorization and tenant isolation checked for every affected path.
- [ ] Unit/integration/E2E tests added or updated as applicable; actual output attached.
- [ ] Data migrations, failure handling, concurrency, rollback and version compatibility reviewed when relevant.
- [ ] Accessibility, localization, error states and performance reviewed where relevant.
- [ ] Documentation/OpenAPI/config schemas/runbooks updated; review completed.
- [ ] PR/reference and evidence recorded; unresolved issues assigned rather than silently marked done.

## Non-functional acceptance register

| Objective from source §28 | Verification owner | Evidence / decision |
|---|---|---|
| Availability — 99.5% monthly | E25 (E20/E23 for security/recovery) | Unmeasured — attach evidence or documented scope decision |
| Normal record API latency — p95 below 500 ms under defined test load | E25 (E20/E23 for security/recovery) | Unmeasured — attach evidence or documented scope decision |
| Common grid queries — p95 below 1 second | E25 (E20/E23 for security/recovery) | Unmeasured — attach evidence or documented scope decision |
| Usability — Responsive desktop and mobile | E25 (E20/E23 for security/recovery) | Unmeasured — attach evidence or documented scope decision |
| Accessibility — WCAG 2.2 AA target | E25 (E20/E23 for security/recovery) | Unmeasured — attach evidence or documented scope decision |
| Recovery point objective — 24 hours initially | E25 (E20/E23 for security/recovery) | Unmeasured — attach evidence or documented scope decision |
| Recovery time objective — 4 hours initially | E25 (E20/E23 for security/recovery) | Unmeasured — attach evidence or documented scope decision |
| Supported pilot scale — 10–20 organizations | E25 (E20/E23 for security/recovery) | Unmeasured — attach evidence or documented scope decision |
| Data volume test — 100,000 records per test entity | E25 (E20/E23 for security/recovery) | Unmeasured — attach evidence or documented scope decision |
| Security baseline — Applicable OWASP ASVS Level 2 controls | E25 (E20/E23 for security/recovery) | Unmeasured — attach evidence or documented scope decision |
| Browser support — Supported Chrome, Edge, Firefox and Safari versions | E25 (E20/E23 for security/recovery) | Unmeasured — attach evidence or documented scope decision |
| Localization — Externalized UI text, tenant timezone and currency | E25 (E20/E23 for security/recovery) | Unmeasured — attach evidence or documented scope decision |

## Release sign-off template

```text
Release / commit:
Date / owner / reviewer:
Enabled scope and excluded features:
PRD acceptance results:
Test report (T/X IDs, actual pass/fail):
Gap register (open risks, mitigation owners):
Security/privacy review:
Restore evidence and measured RPO/RTO:
Pilot UAT / customer evidence:
Billing/support readiness:
Go / no-go decision and rationale:
Rollback / incident contacts:
```

## Suggested issue template

```markdown
### [E##-##] Task title
Priority / release:
Owner:
Estimate / actual hours:
Dependencies:
User story or technical objective:
Scope / out of scope:
Acceptance criteria:
- [ ] ...
Test IDs / gap IDs:
Implementation notes / PR:
Evidence:
Blockers / decisions:
Status: Open
```

## First five actions

1. Execute E01 discovery and seek payment intent before committing to full platform development.
2. Freeze the assisted purchase-request MVP in the PRD and audit FormixUI reuse/IP assumptions (E02).
3. Produce the SDD/ADRs with explicit tenancy, versioning and permission decisions (E03).
4. Initialize the repository and two-tenant fixtures (E04–E07).
5. Build the synthetic vertical slice, run its tests and re-estimate the remaining work based on actual effort.

**Planning limitations:** This checklist is derived from the supplied master plan; it introduces proposed engineering details, sequencing, triage severity and additional tests to make that plan executable. It does not establish customer demand, actual code quality, legal compliance, hosting costs or test results. No feature/task is marked complete. The expanded backlog is not a promise that all tasks fit the original 671-hour estimate. Reprioritize and estimate after discovery and the first vertical slice.

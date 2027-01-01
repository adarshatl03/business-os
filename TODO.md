# Dynamic Business Workflow Builder — User Stories & Implementation TODO

**Version:** 2.0 · **Status:** proposed / not started · **Source:** [Master Product, Architecture & Execution Plan](./docs/MASTER_PLAN.md) (30 December 2026).

This is an implementation-oriented decomposition of the source plan for a solo founder. It includes business discovery, product design, engineering, security, QA, operational readiness and post-MVP growth. All checkboxes start unchecked: no repository audit, development, tests, customer validation or release has been performed by creating this file.

## Story hierarchy and tracking

**Stage → Epic → Story → Implementation task.** This file restructures the [original task backlog](./docs/IMPLEMENTATION_BACKLOG.md) into 101 outcome-oriented stories under the same 30 epics, preserving all 363 original implementation task IDs and descriptions. Stories are new planning items; they are not additional implementation tasks. User-facing stories use actor, goal and benefit; architecture, QA and operational work uses technical enablers, while discovery and commercial work uses business/delivery stories.

- Story IDs follow `US-EE-SS` (epic and story sequence); task IDs remain `E##-##`. The story inherits the priority, prerequisites and release gate of its epic. Task-level prerequisites must be confirmed before sprint commitment. Do not interpret the ordering as a fully resolved dependency graph.
- Check a task only after its original task requirements and evidence are satisfied. Check the parent story only after all its applicable subtasks, story acceptance criteria and shared definition of done pass. The epic acceptance criteria, release gates and verification appendices still apply. Conditional or deferred work requires an explicit documented scope decision, not a false completion.
- Default owner: founder; reassign roles for actual execution and seek external review where required. All checkboxes are unchecked. Story/task estimates are not allocated; use actual vertical-slice effort to estimate.
- Gap and test mappings in the source appendices remain linked through the stable task and epic IDs. The stories do not replace the 50-gap register or the 55 verification scenarios.

## Story index

| Story | Epic | Outcome | Tasks |
|---|---|---|---:|
| US-01-01 | E01 | Define and reach target customers | 3 |
| US-01-02 | E01 | Validate the business problem and differentiation | 5 |
| US-01-03 | E01 | Secure paid pilot intent | 5 |
| US-02-01 | E02 | Define personas, journeys and release scope | 6 |
| US-02-02 | E02 | Confirm IP and permitted data | 3 |
| US-02-03 | E02 | Baseline the PRD and delivery process | 3 |
| US-03-01 | E03 | Define system boundaries and metadata versions | 4 |
| US-03-02 | E03 | Design integrity, querying and schema evolution | 5 |
| US-03-03 | E03 | Finalize APIs, asynchronous design and threat model | 5 |
| US-04-01 | E04 | Initialize the full-stack repository | 4 |
| US-04-02 | E04 | Run reproducible local environments | 3 |
| US-04-03 | E04 | Automate quality checks | 3 |
| US-04-04 | E04 | Publish development contracts and runbook | 3 |
| US-05-01 | E05 | Register and verify accounts | 2 |
| US-05-02 | E05 | Sign in, sign out and recover access | 4 |
| US-05-03 | E05 | Protect privileged accounts and complete identity UI | 4 |
| US-06-01 | E06 | Create organizations and invite members | 5 |
| US-06-02 | E06 | Manage organization lifecycle | 3 |
| US-06-03 | E06 | Enforce tenant boundaries throughout the stack | 4 |
| US-07-01 | E07 | Define roles and central authorization | 3 |
| US-07-02 | E07 | Restrict record and field access | 5 |
| US-07-03 | E07 | Audit protected actions and support access | 4 |
| US-08-01 | E08 | Create and organize an application | 4 |
| US-08-02 | E08 | Publish versioned applications | 4 |
| US-08-03 | E08 | Preview and recover application versions | 4 |
| US-09-01 | E09 | Define entity and field metadata | 2 |
| US-09-02 | E09 | Configure common field types | 4 |
| US-09-03 | E09 | Configure lookups, system fields and attachments | 4 |
| US-09-04 | E09 | Manage field definitions safely | 3 |
| US-10-01 | E10 | Create and maintain generic records | 6 |
| US-10-02 | E10 | Enforce relationships, uniqueness and numbering | 4 |
| US-10-03 | E10 | Prevent lost updates and recover records | 5 |
| US-11-01 | E11 | Protect field dependencies and historical values | 4 |
| US-11-02 | E11 | Preview and execute schema migrations | 4 |
| US-11-03 | E11 | Recover failed migrations and preserve live workflows | 4 |
| US-12-01 | E12 | Compile authorized dynamic queries | 4 |
| US-12-02 | E12 | Search, sort and save record filters | 4 |
| US-12-03 | E12 | Bound and benchmark query execution | 3 |
| US-13-01 | E13 | Evaluate typed business conditions consistently | 5 |
| US-13-02 | E13 | Configure conditional form and workflow rules | 3 |
| US-13-03 | E13 | Reject malformed or excessive expressions | 2 |
| US-14-01 | E14 | Render configurable form layouts | 4 |
| US-14-02 | E14 | Render authorized forms with rules and attachments | 5 |
| US-14-03 | E14 | Design, preview and submit multiple forms | 4 |
| US-15-01 | E15 | Navigate generated applications and records | 3 |
| US-15-02 | E15 | Customize grids and saved views | 4 |
| US-15-03 | E15 | Configure views and export authorized data | 3 |
| US-16-01 | E16 | Define and validate workflow lifecycles | 4 |
| US-16-02 | E16 | Execute conditional approval workflows | 5 |
| US-16-03 | E16 | Make workflow transitions atomic and replay-safe | 2 |
| US-16-04 | E16 | Complete tasks and handle workflow exceptions | 3 |
| US-16-05 | E16 | Control overrides, reapproval and workflow configuration | 4 |
| US-17-01 | E17 | Upload and quarantine private files | 5 |
| US-17-02 | E17 | Access and manage attachments safely | 5 |
| US-18-01 | E18 | Preview spreadsheet imports | 4 |
| US-18-02 | E18 | Execute and monitor bounded imports | 2 |
| US-18-03 | E18 | Export records and organization data securely | 5 |
| US-19-01 | E19 | Dispatch durable tenant-aware business events | 4 |
| US-19-02 | E19 | Retry failed events without duplicate effects | 2 |
| US-19-03 | E19 | Deliver workflow notifications reliably | 5 |
| US-20-01 | E20 | Verify tenancy and authorization controls | 3 |
| US-20-02 | E20 | Harden runtime, credentials and resource limits | 5 |
| US-20-03 | E20 | Secure files, logs, dependencies and support | 4 |
| US-20-04 | E20 | Complete security release review | 2 |
| US-21-01 | E21 | Install a metadata-driven purchase request template | 5 |
| US-21-02 | E21 | Prove the complete purchase workflow | 4 |
| US-21-03 | E21 | Demonstrate and validate the reusable vertical slice | 3 |
| US-22-01 | E22 | Define subscription plans and lifecycle | 3 |
| US-22-02 | E22 | Enforce and display entitlements | 3 |
| US-22-03 | E22 | Process and reconcile payments when enabled | 3 |
| US-22-04 | E22 | Audit billing changes and verify unit economics | 3 |
| US-23-01 | E23 | Provision isolated deployable environments | 3 |
| US-23-02 | E23 | Release and roll back safely | 2 |
| US-23-03 | E23 | Observe platform health | 2 |
| US-23-04 | E23 | Restore data and manage incidents and costs | 5 |
| US-24-01 | E24 | Define privacy, ownership and retention policies | 4 |
| US-24-02 | E24 | Export and offboard a tenant | 3 |
| US-24-03 | E24 | Establish customer support and incident governance | 4 |
| US-25-01 | E25 | Build traceable automated verification | 6 |
| US-25-02 | E25 | Verify end-to-end and security journeys | 2 |
| US-25-03 | E25 | Measure representative performance | 2 |
| US-25-04 | E25 | Verify accessibility and localization | 3 |
| US-25-05 | E25 | Exercise recovery and certify the release | 3 |
| US-26-01 | E26 | Onboard a paid pilot safely | 5 |
| US-26-02 | E26 | Measure customer value and commercial viability | 4 |
| US-26-03 | E26 | Decide whether to launch commercially | 3 |
| US-27-01 | E27 | Configure organization structure and custom access | 3 |
| US-27-02 | E27 | Build advanced forms and formulas | 3 |
| US-27-03 | E27 | Design advanced views and workflows visually | 2 |
| US-27-04 | E27 | Reuse configurations and self-serve onboarding | 4 |
| US-28-01 | E28 | Configure advanced approval routing | 2 |
| US-28-02 | E28 | Build bounded configurable automations | 5 |
| US-28-03 | E28 | Connect external systems securely | 3 |
| US-28-04 | E28 | Report and reuse the workflow platform | 3 |
| US-29-01 | E29 | Connect applications and workflows | 2 |
| US-29-02 | E29 | Collect external submissions and richer data | 2 |
| US-29-03 | E29 | Extend visual views and branded access | 2 |
| US-29-04 | E29 | Expand the connected business catalog | 3 |
| US-30-01 | E30 | Provide enterprise identity and governance | 3 |
| US-30-02 | E30 | Introduce governed orchestration and extensions | 3 |
| US-30-03 | E30 | Establish enterprise delivery and partner operations | 2 |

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

**Implementation tasks:** 363 across 101 stories and 30 epics (excludes verification appendices and release sign-offs).

---

# Stage A — Discovery and product definition

**Indicative timing:** Weeks 1–2 (ongoing). **Exit:** A paid-pilot opportunity and reviewed PRD; no large build commitment before validation.

## E01 — Market discovery and paid pilot validation

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** None · **Source:** §1–3, §21–23, §31–32.

**Acceptance / definition of done:** One buyer agrees to a scoped paid pilot or provides credible written purchase intent; otherwise revise the problem and repeat discovery.

- [ ] **US-01-01 — Define and reach target customers**

    **Type:** Business / delivery story · **Priority:** P0 · **Parent:** `E01` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a founder, I want to identify relevant prospects and plan structured interviews, so that outreach targets businesses with a repeatable approval problem.

    **Acceptance criteria (all applicable must be verified):**

    - ICP and 50-prospect list are documented.
    - interview script covers process volume, pain and purchase authority.

    **Implementation tasks:**

    - [ ] **E01-01** — Define ICP: Kerala construction/service SMEs with 10–50 staff, recurring purchase approvals, decision-maker and a budget.
    - [ ] **E01-02** — Build a lead list of 50 businesses with business contact channels, decision-maker role, process hypothesis and outreach status.
    - [ ] **E01-03** — Prepare interview script covering existing spreadsheet/manual process, monthly volume, approval roles, errors, delays, current cost and purchase authority.

- [ ] **US-01-02 — Validate the business problem and differentiation**

    **Type:** Business / delivery story · **Priority:** P0 · **Parent:** `E01` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a founder, I want to measure existing workflows and compare alternatives, so that the opportunity is supported by evidence rather than opinions.

    **Acceptance criteria (all applicable must be verified):**

    - 20 interview records and baseline samples are available.
    - competitor comparison and eight hypotheses are classified with evidence and a buyer value estimate.

    **Implementation tasks:**

    - [ ] **E01-04** — Interview 20 decision-makers and record anonymized observations; distinguish actual pain from opinions about the proposed product.
    - [ ] **E01-05** — Collect sample redacted purchase forms and process maps with permission; record current baseline turnaround and rework.
    - [ ] **E01-06** — Compare the source plan's seven competitor products against the same use case, including setup burden, supported workflows, pricing structure and export; date the evidence.
    - [ ] **E01-07** — Test all eight differentiation hypotheses in source §3; mark each confirmed, contradicted or unknown with evidence.
    - [ ] **E01-08** — Define the buyer's expected measurable benefit, replacement cost and minimum viable subscription willingness.

- [ ] **US-01-03 — Secure paid pilot intent**

    **Type:** User story · **Priority:** P0 · **Parent:** `E01` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a prospective business owner, I want to evaluate a prototype and a concrete commercial offer, so that I can decide whether the solution is worth buying.

    **Acceptance criteria (all applicable must be verified):**

    - Five demos and pricing responses are recorded.
    - three commitments are sought and at least one credible paid-pilot opportunity supports a documented go/no-go decision.

    **Implementation tasks:**

    - [ ] **E01-09** — Build a clickable purchase-request prototype with requester, manager, finance and administrator journeys; use synthetic data.
    - [ ] **E01-10** — Demo the prototype to five businesses; record objections, scope changes and price responses.
    - [ ] **E01-11** — Test setup fee and monthly fee separately; track proposed price, counteroffer and outcome.
    - [ ] **E01-12** — Seek three pilot commitments; document at least one credible paid-pilot opportunity with scope, decision-maker and next step.
    - [ ] **E01-13** — Write a go/no-go discovery decision; pivot if no repeatable problem or payment intent emerges.

## E02 — PRD, release scope and founder constraints

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E01 (discovery findings) · **Source:** §2, §24–26, §30, §32, §33/Immediate deliverables.

**Acceptance / definition of done:** PRD reviewed against pilot needs; MVP versus V1–V3 scope and success criteria explicitly agreed.

- [ ] **US-02-01 — Define personas, journeys and release scope**

    **Type:** Business / delivery story · **Priority:** P0 · **Parent:** `E02` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a product owner, I want to agree on the supported purchase workflow and release boundaries, so that the team can build a narrowly scoped pilot.

    **Acceptance criteria (all applicable must be verified):**

    - Personas and end-to-end scenarios are documented.
    - scope, release gates, manual configuration and justified exclusions are explicit.

    **Implementation tasks:**

    - [ ] **E02-01** — Document user personas: owner, builder, requester, manager, finance approver, auditor and platform operator.
    - [ ] **E02-02** — Write user journeys and acceptance scenarios for purchase request from setup to audited final outcome.
    - [ ] **E02-03** — Define assisted MVP scope, supported field subset, fixed pilot template, tenant/user/record limits and exclusions.
    - [ ] **E02-04** — Freeze release classification: prototype (synthetic only), assisted pilot (real data gates), commercial MVP, V1, V2 and V3.
    - [ ] **E02-05** — Resolve conflicts between full P0 inventory and narrower pilot scope; defer only with rationale and owner, never waive isolation/security gates for real data.
    - [ ] **E02-06** — Define initial manual configuration process versus customer self-service responsibilities.

- [ ] **US-02-02 — Confirm IP and permitted data**

    **Type:** Business / delivery story · **Priority:** P0 · **Parent:** `E02` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a founder, I want to review independent development, reuse rights and permitted data classes, so that the pilot avoids unauthorized IP reuse and high-risk data.

    **Acceptance criteria (all applicable must be verified):**

    - Employment and license reviews are documented.
    - FormixUI reuse/fallback decision and permitted data classifications are recorded.

    **Implementation tasks:**

    - [ ] **E02-07** — Review employment agreement, side-work restrictions and IP ownership; use personal accounts, code and equipment only.
    - [x] **E02-08** — Audit FormixUI source, license, dependency licenses, accessibility, compatibility and reuse suitability; record fallback components if needed. Evidence: [FORMIXUI_AUDIT.md](docs/FORMIXUI_AUDIT.md) records MIT license, outdated Formik/Yup/`0.0.8` package, Next.js/RHF/Zod 4 incompatibility as a dependency, native `input`/`select`/`textarea` controls, and the copy-source fallback in `apps/web/src/vendor/formix-ui` with the MIT notice. Founder confirmed the audit on 2026-12-31.
    - [ ] **E02-09** — Define customer data classes permitted in pilot; exclude high-risk identity/bank/medical documents unless separately approved and safeguarded.

- [ ] **US-02-03 — Baseline the PRD and delivery process**

    **Type:** Business / delivery story · **Priority:** P0 · **Parent:** `E02` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a product owner, I want to maintain an approved PRD and controlled backlog, so that changes and capacity are managed transparently.

    **Acceptance criteria (all applicable must be verified):**

    - PRD includes NFRs and success metrics.
    - backlog ownership, evidence fields, capacity and re-estimation checkpoint are established.

    **Implementation tasks:**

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

- [x] **US-03-01 — Define system boundaries and metadata versions**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E03` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an architect, I want to specify modules, ownership and immutable configuration identities, so that all applications use coherent platform contracts.

    **Acceptance criteria (all applicable must be verified):**

    - Context/container diagrams and module dependencies are documented.
    - ownership and version model cover each configuration type.

    **Implementation tasks:**

    - [x] **E03-01** — Write system context and container diagrams for Studio, Runtime, Admin, API, PostgreSQL, storage and workers. Evidence: [SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md) §1. ADR-001 accepted 2026-12-30.
    - [x] **E03-02** — Define Django modular monolith boundaries, dependency directions and service APIs; prohibit business logic in HTTP controllers or UI only. Evidence: [SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md) §2.
    - [x] **E03-03** — Decide workspace versus organization ownership and whether entities can be shared across applications later. Evidence: [SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md) §3 and [DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) §1. ADR-002 accepted 2026-12-30.
    - [x] **E03-04** — Define immutable IDs and version model for entities, fields, forms, views, rules, workflows and application snapshots. Evidence: [SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md) §4. ADR-004 accepted 2026-12-30.

- [x] **US-03-02 — Design integrity, querying and schema evolution**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E03` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an architect, I want to define persistence, authorization and transaction semantics, so that dynamic data can evolve without isolation or integrity failures.

    **Acceptance criteria (all applicable must be verified):**

    - Schema, query AST, permissions and transaction boundaries are specified.
    - migration compatibility and recovery strategy are documented.

    **Implementation tasks:**

    - [x] **E03-05** — Design JSONB payload schema plus relational record links, unique values, revision history and tenant-aware constraints. Evidence: [DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) §§4–5. ADR-003 accepted 2026-12-30.
    - [x] **E03-06** — Decide index strategy, query AST, supported operators, type coercion, null/empty semantics and query limits. Evidence: [SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md) §5 and [DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) §7.
    - [x] **E03-07** — Write authorization policy precedence, default deny, record scopes and field mask rules; separate builders from production data readers. Evidence: [SECURITY.md](docs/SECURITY.md) §2.
    - [x] **E03-08** — Model transaction boundaries for writes, approvals, outbox events, unique values and auto-number generation. Evidence: [SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md) §6 and [DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) §8.
    - [x] **E03-09** — Design schema migration, compatibility checks, rollback/recovery and historical record interpretation. Evidence: [DATABASE_DESIGN.md](docs/DATABASE_DESIGN.md) §8 and [SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md) §11. ADR-004 accepted 2026-12-30.

- [x] **US-03-03 — Finalize APIs, asynchronous design and threat model**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E03` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an architect, I want to baseline service contracts and review security decisions, so that implementation has testable architecture constraints.

    **Acceptance criteria (all applicable must be verified):**

    - API and job contracts, threat model and ADRs exist.
    - SDD traces all 50 source gaps and unresolved decisions to acceptance criteria.

    **Implementation tasks:**

    - [x] **E03-10** — Define API versioning, validation error structure, pagination, request IDs, concurrency and idempotency contract. Evidence: [API_SPECIFICATION.md](docs/API_SPECIFICATION.md) §§1, 4 and 6. Not a generated OpenAPI document.
    - [x] **E03-11** — Design asynchronous tenant context, job retries, scheduling and external side-effect delivery semantics. Evidence: [SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md) §8. ADR-007 accepted 2026-12-30.
    - [x] **E03-12** — Define threat model and abuse cases: tenant escape, IDOR, export leaks, cache leaks, injection, privilege escalation, file and webhook abuse. Evidence: [SECURITY.md](docs/SECURITY.md) §§1, 3 and 3.1.
    - [x] **E03-13** — Record technology choices and rejected alternatives as ADRs, including shared DB + RLS, JSONB vs EAV, state machine vs BPMN, and deferred infrastructure. Evidence: [docs/adr/README.md](docs/adr/README.md). ADR-001 through ADR-009 accepted 2026-12-30.
    - [x] **E03-14** — Write SDD and review against all 50 source gaps; create testable acceptance criteria for design decisions still unresolved. Evidence: [SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md) §12. Gaps remain Open.

## E04 — Repository, local development and CI foundation

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E02, E03 · **Source:** §14–15, §18, §29.

**Acceptance / definition of done:** Clean checkout runs web/API/database and automated checks; no secrets committed.

- [x] **US-04-01 — Initialize the full-stack repository**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E04` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a developer, I want to create a reproducible repository with web and API packages, so that development begins from a consistent baseline.

    **Acceptance criteria (all applicable must be verified):**

    - Repository structure and branch policy exist.
    - supported dependencies are locked and required frontend adapters are configured.

    **Implementation tasks:**

    - [x] **E04-01** — Initialize private repository or authorized repository with license, README, contribution rules and branch protection. Evidence: proprietary [LICENSE](LICENSE), [README.md](README.md), [CONTRIBUTING.md](CONTRIBUTING.md), remote `git@github.com:adarshatl03/business-os.git`. Founder made the repository public. Ruleset `protect-develop-main` is active on `develop` and `main`: deletion restricted, force-push blocked, pull request required with 0 approving reviews, and required status check `checks` from GitHub Actions.
    - [x] **E04-02** — Create apps/web, apps/api, packages, templates, infrastructure, docs and tests/e2e directories as needed. Evidence: directories exist, including `.github/workflows`.
    - [x] **E04-03** — Initialize Next.js/TypeScript and Django/DRF projects; choose mutually compatible supported versions and commit lockfiles. Evidence: `apps/web/package-lock.json`, `apps/api/requirements.txt`, [ADR-009](docs/adr/0009-pinned-runtimes-and-packages.md). Verified: `manage.py check`, `manage.py test health bootstrap`, `npm run lint`, `npm run typecheck`, `npm run build`.
    - [x] **E04-04** — Configure Tailwind and FormixUI adapter, React Hook Form/Zod, TanStack Query/Table and Zustand only where required. Evidence: Tailwind in `apps/web`, vendored FormixUI native-control source in `apps/web/src/vendor/formix-ui`, [FORMIXUI_AUDIT.md](docs/FORMIXUI_AUDIT.md). No `formix-ui` package dependency. Zustand omitted because designer state is not required. Verified: web lint/format/typecheck/Vitest, `infrastructure/scripts/check.sh`, `infrastructure/scripts/e2e.sh`, and browser preview of native input/select/checkbox validation and submit on `http://localhost:3001/`.

- [x] **US-04-02 — Run reproducible local environments**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E04` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a developer, I want to start the database and application using documented configuration, so that setup is repeatable without leaking secrets.

    **Acceptance criteria (all applicable must be verified):**

    - Local services boot with health checks and seed data.
    - environment files exclude credentials and reset commands identify destructive operations.

    **Implementation tasks:**

    - [x] **E04-05** — Configure PostgreSQL local container, migrations, seed script and health checks; add optional worker/storage services only when used. Evidence: Compose `postgres:16.6-alpine` on host port 54329, `manage.py migrate`, `seed_synthetic`, `/api/v1/health` and `/api/v1/ready`. Worker/storage omitted because unused. PostgreSQL tests: `manage.py test health bootstrap` with `DATABASE_URL`.
    - [x] **E04-06** — Define .env.example and separate local, test, staging, production settings; keep credentials out of Git and client bundles. Evidence: `.env.example`, `.gitignore`, `apps/api/config/settings_*.py`. Follow-on: staging and production require `CSRF_TRUSTED_ORIGINS`, Secure cookies, SSL redirect and HSTS. REST defaults to authenticated access. Verified: `check.sh` exit 0, Pytest 143 passed.
    - [x] **E04-07** — Create Docker Compose and reproducible startup/reset commands with explicit destructive-action warnings. Evidence: `infrastructure/compose.yaml`, `infrastructure/scripts/start-local.sh`, `infrastructure/scripts/reset-local.sh`. Reset without `RESET_CONFIRM=yes` exits 1 and prints a destructive-action warning. Docker Desktop WSL integration for Ubuntu was enabled on 2026-12-30; native `/usr/bin/docker` works in a fresh WSL login shell. Scripts still fall back to Docker Desktop's Windows engine if the Linux CLI cannot reach the socket.

- [x] **US-04-03 — Automate quality checks**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E04` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a developer, I want to run lint, type checking and automated tests in CI, so that regressions and unsafe changes are detected early.

    **Acceptance criteria (all applicable must be verified):**

    - Frontend, Pytest, PostgreSQL integration and Playwright harness run.
    - CI includes builds, scans and restricted credentials.

    **Implementation tasks:**

    - [x] **E04-08** — Configure lint, formatting, type checks, frontend tests and Pytest; include PostgreSQL integration tests rather than SQLite-only tests. Evidence: `infrastructure/scripts/check.sh` exit 0. Ruff, Prettier, `tsc`, Vitest (3 tests), Pytest 4 passed on PostgreSQL. `config.settings_test` raises `ImproperlyConfigured` without `DATABASE_URL`.
    - [x] **E04-09** — Set up Playwright harness with test fixtures and isolated test database/tenants. Evidence: `infrastructure/scripts/e2e.sh` exit 0; 2 Chromium tests passed against isolated `businessos_e2e`. Tenant A/B fixtures remain reserved for E06; see `tests/e2e/fixtures/README.md`.
    - [x] **E04-10** — Configure CI to run checks, build packages and scan dependencies/secrets; pin CI permissions and protect release credentials. Workflow: `.github/workflows/ci.yml` with `contents: read`, pinned action SHAs, gitleaks, npm audit, `check.sh`, web build and Playwright. Local equivalents passed (`scan.sh`, `check.sh`, `e2e.sh`). Runs for `cd8d638`, `3b3b8f9` and `68fa940` failed at Set up Python because `ubuntu-latest` became Ubuntu 26.04, which has no `3.14.4` x64 build. Pull request [#1](https://github.com/adarshatl03/business-os/pull/1) pinned `runs-on: ubuntu-24.04` and merged as `6394bf6`. Green Actions: [CI #5](https://github.com/adarshatl03/business-os/actions/runs/52930195190) on the pull request and [CI #6](https://github.com/adarshatl03/business-os/actions/runs/52930575671) on `develop`. Both jobs completed secret scan, dependency scan, `check.sh`, web build and Playwright. Ruleset `protect-develop-main` now requires status check `checks`.

- [x] **US-04-04 — Publish development contracts and runbook**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E04` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a developer, I want to use typed API contracts, request diagnostics and setup documentation, so that a fresh checkout is verifiable and maintainable.

    **Acceptance criteria (all applicable must be verified):**

    - API schema checks and safe request logging work.
    - a clean checkout follows documented setup and test commands successfully. `git clone` of local `develop` at `6394bf6` into `/tmp/businessos-clean-checkout` followed install, generated Fernet key, migrate, seed, `manage.py check`, web build, `/api/v1/health`, `/api/v1/ready`, `check.sh` (Pytest 146 passed), `scan.sh` and `e2e.sh` (Playwright 5 passed) against isolated database `businessos_clean`. On 2026-12-31 the founder ran `RESET_CONFIRM=yes infrastructure/scripts/reset-local.sh`. Recreating with `start-local.sh` migrated the documented default `businessos` database, `manage.py migrate --check` exited 0, `/api/v1/health` and `/api/v1/ready` returned 200, `check.sh` exited 0 with Pytest 148 passed, `scan.sh` exited 0, and `e2e.sh` exited 0 with Playwright 5 passed.

    **Implementation tasks:**

    - [x] **E04-11** — Generate typed API client or shared OpenAPI contract; add schema change checks. Evidence: `manage.py export_openapi` writes `contracts/openapi.v1.json` from implemented health, identity, organization, membership, invitation and tenant metadata export routes. `infrastructure/scripts/check-openapi.sh` exit 0. Schema path tests and Vitest typed client tests cover the committed contract. `drf-spectacular==0.30.0` generates schema on Django 6.1.4 / DRF 3.18.3 even though its published classifiers stop at Django 6.0 / DRF 3.17.
    - [x] **E04-12** — Add structured logs with request IDs, safe error handling and minimal health/readiness endpoints. Evidence: `RequestIdMiddleware` accepts `X-Request-Id` matching `^[A-Za-z0-9._-]{8,128}$` or generates one; every response returns the header. JSON logs include request ID and omit Authorization. DRF errors use `{error:{code,message,requestId}}`. Validation field errors include `fieldId` using the serializer field name. Already-enabled MFA returns `MFA_ALREADY_ENABLED`. Pytest 9 passed. `/api/v1/health` and `/api/v1/ready` remain the minimal probes. Later `check.sh` exit 0 and Pytest 145 passed. Follow-on API responses send `Cache-Control: no-store`.
    - [x] **E04-13** — Document local setup, test commands, migration procedure and troubleshooting; verify with fresh checkout. Evidence: `docs/LOCAL_SETUP.md`. `git clone` of local `develop` at `6394bf6` into `/tmp/businessos-clean-checkout` followed install, generated Fernet key, migrate, seed, `manage.py check`, web build, health/ready, `check.sh` (Pytest 146 passed), `scan.sh` and `e2e.sh` (Playwright 5 passed) against isolated database `businessos_clean`. Web typecheck runs `next typegen` first so a clean tree does not depend on generated `.next` types. Follow-on docs require a generated Fernet key and reject the `.env.example` placeholder. On 2026-12-31 the founder authorized and ran the Compose volume reset. Recreating with `start-local.sh` migrated the documented default `businessos` `DATABASE_URL`, `manage.py migrate --check` exited 0, and local `check.sh` (Pytest 148 passed), `scan.sh` and `e2e.sh` (Playwright 5 passed) then succeeded.

## E05 — Identity, session and account lifecycle

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E03, E04 · **Source:** §5, §13, §17.

**Acceptance / definition of done:** Verified users can sign in/out safely, revoked sessions cannot access private APIs, and privileged accounts use MFA before real-data release.

- [x] **US-05-01 — Register and verify accounts**

    **Type:** User story · **Priority:** P0 · **Parent:** `E05` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a new user, I want to create and verify my account, so that I can activate my identity securely.

    **Acceptance criteria (all applicable must be verified):**

    - Normalized identity is unique under the chosen policy.
    - expired/replayed verification tokens fail and resend requests are throttled.

    **Implementation tasks:**

    - [x] **E05-01** — Define custom user model before initial migration; decide normalized email identity, verification and account states. Evidence: `identity.User` with UUID PK, `AUTH_USER_MODEL`, trim+casefold unique email, states `pending_verification`/`active`/`deactivated`, [ADR-010](docs/adr/0010-global-email-identity.md) accepted 2026-12-31. Verified: `manage.py check`, Pytest 19 passed including unique/concurrent email and DB constraints. A database that still has Django `auth_user` cannot migrate in place (`InconsistentMigrationHistory`). On 2026-12-31 the default local `businessos` database was reset, recreated, and migrated, including `identity.0001_initial`.
    - [x] **E05-02** — Implement signup, verification token expiry/single use, resend throttling and email enumeration-safe responses. Evidence: `POST /api/v1/auth/register`, `/auth/verify-email`, `/auth/resend-verification`; digest tokens in `identity.EmailVerificationToken`; locmem/console mail. Verified: Pytest 28 passed including expired/replayed tokens, safe duplicate register/resend, and resend 429. `infrastructure/scripts/check.sh` and `e2e.sh` exit 0.

- [x] **US-05-02 — Sign in, sign out and recover access**

    **Type:** User story · **Priority:** P0 · **Parent:** `E05` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an account holder, I want to authenticate, manage sessions and reset my password, so that my account remains usable without weakening security.

    **Acceptance criteria (all applicable must be verified):**

    - Session expiry/revocation and password-reset replay protections work.
    - CSRF where applicable and brute-force controls reject unsafe requests.

    **Implementation tasks:**

    - [x] **E05-03** — Implement login/logout and secure session or token strategy; use secure HTTP-only cookies and CSRF controls where applicable. Evidence: `GET /api/v1/auth/csrf`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`; HttpOnly SameSite=Lax session cookie; CSRF on identity POSTs. Verified: Pytest 33 passed including session rotation, CSRF 403, generic login failure, logout revocation. `check.sh` and `e2e.sh` exit 0. Password reset, multi-device revocation and stronger brute-force controls remain E05-04–E05-06.
    - [x] **E05-04** — Implement forgot/reset password with time-limited single-use tokens and session revocation policy. Evidence: `POST /api/v1/auth/password/forgot` and `/auth/password/reset`; digest tokens in `identity.PasswordResetToken` with 1-hour expiry; successful reset revokes Django sessions. Verified: Pytest password-reset cases for safe forgot responses, replay, expiry, throttle, CSRF and session revocation. Browser reset on `/reset-password` succeeded against the isolated e2e database.
    - [x] **E05-05** — Implement session expiry, revocation, logout across devices and deactivated-user rejection. Evidence: 8-hour `SESSION_COOKIE_AGE`; `POST /api/v1/auth/logout-all`; deactivated `is_active` rejects `/auth/me` and login. Verified: Pytest expired-session, deactivated-session and logout-all cases. Playwright identity flow signs out of all devices and `/account` redirects to `/sign-in`.
    - [x] **E05-06** — Add login rate limiting, brute-force protection, strong password hashing and generic authentication errors. Evidence: failed-login email lockout, IP attempt throttle, PBKDF2 hashers in non-test settings, generic `Invalid email or password.` Verified: Pytest lockout after failed logins, success clears the failure count, CSRF 403, anonymous `/auth/me` 401.

- [x] **US-05-03 — Protect privileged accounts and complete identity UI**

    **Type:** User story · **Priority:** P0 · **Parent:** `E05` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a platform administrator, I want to use MFA and accessible identity screens, so that privileged access and account recovery are secure.

    **Acceptance criteria (all applicable must be verified):**

    - MFA and recovery controls operate before real data.
    - identity screens and API guards pass replay, revoked-session and inactive-account tests.

    **Implementation tasks:**

    - [x] **E05-07** — Implement MFA for platform admins and other privileged users before real customer data; define recovery and reset procedure. Evidence: TOTP enroll/confirm, login challenge, hashed recovery codes, [docs/MFA.md](docs/MFA.md). Privileged currently means `is_staff` or `is_superuser` until tenant roles exist. Follow-on: MFA-enabled sessions without `mfa_verified` are rejected, so Django `/admin/login/` cannot create an API or admin session with password alone. Tenant organization, workspace, membership, invitation, deletion-request, identity user and bootstrap seed admin pages return 403. Django Group admin is unregistered. `/auth/mfa/enroll` and `/auth/mfa/confirm` cannot disable or replace an already enabled authenticator or rotate its recovery codes. Verified: Pytest MFA enroll, challenge, bad code, replay and one-time recovery; `identity/test_admin_mfa.py` 2 passed. Later `check.sh` exit 0, Pytest 130 passed, and `e2e.sh` Playwright 5 passed. After the remaining admin lockdown, `check.sh` exit 0 and Pytest 134 passed. Browser staff enrollment and MFA login succeeded on the isolated e2e database. Operator reset is `manage.py disable_mfa` after out-of-band identity checks; it clears MFA, revokes sessions and requires re-enrollment. Unenrolled privileged sessions can enroll MFA, read `/auth/me` and sign out; organization, operator and Django admin routes return `MFA_ENROLLMENT_REQUIRED`. TOTP secrets are encrypted at rest with Fernet; [ADR-011](docs/adr/0011-mfa-secret-encryption.md) accepted 2026-12-31. Later `check.sh` exit 0, Pytest 140 passed, `scan.sh` exit 0 and `e2e.sh` Playwright 5 passed.
    - [x] **E05-08** — Build sign-up, verification, login, password reset, profile and session UI with accessibility and error states. Evidence: `/sign-up`, `/verify-email`, `/sign-in`, `/mfa`, `/forgot-password`, `/reset-password`, `/account` with labels, loading, status and alert states. Next.js proxies `/api/v1` to `API_PROXY_TARGET`. Verified: Vitest sign-in error; Playwright identity flow; browser register/verify/login/reset/MFA.
    - [x] **E05-09** — Add route guards and API authentication middleware; avoid treating frontend guards as authorization. Evidence: `/account` calls `GET /api/v1/auth/me` and redirects when unauthenticated; API session authentication remains authoritative. Organization and invitation pages redirect unenrolled privileged sessions to `/account`. The API still rejects those routes with `MFA_ENROLLMENT_REQUIRED`. Verified: Playwright and browser `/account` redirect to `/sign-in` after logout; anonymous API `/auth/me` returns 401. Later `check.sh` exit 0 and Pytest 137 passed.
    - [x] **E05-10** — Write integration tests for token replay, CSRF, revoked sessions, inactive users and login abuse. Evidence: identity Pytest covers verification/reset/MFA replay, CSRF, logout-all, deactivated sessions and login lockout. Follow-on: `identity/test_admin_mfa.py` rejects Django admin password login for MFA-enabled staff and denies tenant admin pages after MFA. MFA enroll or confirm after enablement is rejected so the existing secret and recovery codes stay active. Operator `disable_mfa` revokes sessions and requires re-enrollment. Verified: `check.sh` exit 0, Pytest 130 passed including the admin MFA, re-enroll and operator reset cases; `scan.sh` exit 0; `e2e.sh` Playwright 5 passed. Later `check.sh` exit 0 and Pytest 134 passed including Group admin 404 and seed admin 403 after MFA-verified staff login. Unenrolled staff cannot list organizations or open Django admin. MFA secret encryption tests reject plaintext storage, tampering and a missing Fernet key. Health responses include `X-Content-Type-Options`, `X-Frame-Options` and `Referrer-Policy`. Later `check.sh` exit 0, Pytest 140 passed, `scan.sh` exit 0 and `e2e.sh` Playwright 5 passed. Follow-on health responses also send CSP and Permissions-Policy; register and reset password-policy failures include `fieldId` `password`. `check.sh` exit 0, Pytest 145 passed, `scan.sh` exit 0 and `e2e.sh` Playwright 5 passed. CSRF cookie is HttpOnly; browser clients read the token from `/api/v1/auth/csrf`. Later `check.sh` exit 0, Pytest 146 passed and `e2e.sh` Playwright 5 passed.

## E06 — Tenant isolation and organization lifecycle

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E03, E04, E05 · **Source:** §5, §13, §17, §19.

**Acceptance / definition of done:** Two tenants are isolated at API, SQL, cache and worker levels; membership revocation is effective on subsequent requests. Partial evidence: owner-only `DELETE /organizations/{id}/members/{membershipId}` revokes a membership, last-owner removal is blocked, and the revoked member's next organization requests return 404. Two-tenant record, file, export, join and import-worker isolation tests exist. US-06-02 stays open for staged purge.

- [x] **US-06-01 — Create organizations and invite members**

    **Type:** User story · **Priority:** P0 · **Parent:** `E06` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an organization owner, I want to create a tenant, invite users and switch organizations, so that my team can access only its own workspace.

    **Acceptance criteria (all applicable must be verified):**

    - Tenant creation atomically provisions owner/default workspace.
    - invitation and switching validate active membership and UI reflects authorized organizations.

    **Implementation tasks:**

    - [x] **E06-01** — Create organizations, memberships, invitations and default workspace models with immutable tenant IDs. Evidence: `tenancy` models with UUID PKs, unique normalized organization slug, unique active membership, unique pending invitation, one default workspace, composite `(organization_id, id)` keys, invitation digest storage. Verified: `check.sh` Pytest 69 passed including tenant constraint tests; `e2e.sh` migrated `tenancy.0001_initial` on isolated `businessos_e2e`.
    - [x] **E06-02** — Implement transactional organization registration and initial owner/default workspace provisioning. Evidence: authenticated `GET/POST /api/v1/organizations`; create ignores client IDs and atomically writes organization, default workspace and owner membership. Verified: Pytest 76 passed including CSRF, anonymous 401, duplicate slug 409, foreign-org list hiding and concurrent create; `check.sh` and `e2e.sh` exit 0.
    - [x] **E06-03** — Implement member invitations, expiry, revocation, acceptance and duplicate invitation handling. Evidence: owner-only `POST /organizations/{id}/invitations`, revoke, and `POST /invitations/{id}/accept`; digest tokens, 7-day expiry, pending uniqueness, CSRF and invite throttles. Follow-on: owner-only `GET /organizations/{id}/invitations` lists pending invitations without token digests, and the organization page can revoke a listed invitation. Verified: Pytest 81 passed including accept/replay, duplicate 409, foreign org 404, wrong email, revoke and expiry; later `check.sh` Pytest 125 passed including pending list, member 403, stranger 404 and revoked list removal; `e2e.sh` and browser invite/list/revoke exit 0.
    - [x] **E06-04** — Implement tenant switching and active membership resolution on each request; never trust arbitrary tenant headers/subdomains. Evidence: `POST /organizations/{id}/switch` and `GET /organizations/current` revalidate active membership; `X-Organization-Id` is a selector only. Verified: Pytest 85 passed including switch, foreign header 404, mismatched selectors `TENANT_CONTEXT_INVALID`, and revoked membership clearing current tenant; `check.sh` and `e2e.sh` exit 0.
    - [x] **E06-05** — Build organization list/switcher, member list, invitation, role assignment and settings UI. Evidence: `/organizations`, `/organizations/{id}` and `/invitations/accept` with session guards; owner settings, member list, invite and role controls. Follow-on: members can read organization settings and the member list, but the organization page hides Save settings, invite, pending invitations, member removal and transfer from non-owners. Verified: Vitest create-error state; Playwright 4 passed including create/invite/accept; browser create, settings save, invitation send and signed-out redirect on isolated e2e servers. Later member UI slice: `check.sh` exit 0, Pytest 125 passed, Vitest 15 passed; `e2e.sh` Playwright 5 passed including member organization page without Save settings or invite controls; browser member view showed read-only settings on desktop and 390×844, and the owner could still save settings.

- [ ] **US-06-02 — Manage organization lifecycle**

    **Type:** User story · **Priority:** P0 · **Parent:** `E06` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an organization owner, I want to transfer ownership, suspend or close the organization, so that ownership and customer data are not accidentally lost.

    **Acceptance criteria (all applicable must be verified):**

    - Last-owner removal is blocked.
    - lifecycle states enforce allowed operations and export/deletion is orchestrated rather than immediate destructive removal.

    **Implementation tasks:**

    - [x] **E06-06** — Implement owner transfer with explicit authorization and prevent accidental removal of last owner. Evidence: owner-only `POST /organizations/{id}/transfer-owner` reauthenticates with password and MFA when enabled, then atomically promotes the target member and demotes the previous owner; last owner cannot be demoted. Verified: `check.sh` Pytest 96 passed including transfer, reauth, CSRF, tenant hiding and MFA; Playwright 4 passed including transfer and last-owner demotion; browser transfer and last-owner block on isolated e2e servers.
    - [x] **E06-07** — Implement suspended, active, closing and deleted tenant states; define permitted actions for each. Evidence: members can read/switch active, suspended and closing organizations; writes, invites, role changes, transfer and close require `active`; owner close/reopen reauthenticate; deleted organizations return 404 and rows are not removed. Follow-on: staff operators can suspend, unsuspend and mark deleted with `POST /operator/organizations/{id}/suspend`, `/unsuspend` and `/mark-deleted` after CSRF and password reauthentication. Those routes return organization metadata only and tenant owners receive 403. Mark-deleted requires `closing` plus a pending deletion request, hides the tenant and does not remove rows. Verified: `check.sh` Pytest 101 passed including lifecycle, tenant hiding and write blocks; Playwright 4 passed including close/reopen; browser close, blocked writes and reopen on isolated e2e servers. Later `check.sh` exit 0, Pytest 133 passed including operator suspend, unsuspend, owner 403, CSRF, password reauth and guessed-ID 404. After mark-deleted, `check.sh` exit 0, Pytest 134 passed and `scan.sh` exit 0. Operator routes now require completed MFA; unenrolled staff receive `MFA_ENROLLMENT_REQUIRED`. Later `check.sh` exit 0 and Pytest 137 passed.
    - [x] **E06-08** — Design tenant export and deletion orchestration; integrate with E19 and E24 rather than deleting blindly. Evidence: [docs/TENANT_OFFBOARDING.md](docs/TENANT_OFFBOARDING.md) defines close → export → deletion request → staged purge, with E17–E19/E23/E24 integration and a ban on immediate row deletion. Verified: close leaves active memberships in place; `tenancy/test_lifecycle_api.py` 5 passed.
    - Partial lifecycle evidence after E06-08: owner-only `POST /organizations/{id}/export` records `last_metadata_exported_at`. After close and that export, owner-only `POST /organizations/{id}/deletion-requests` persists a pending request, keeps tenant rows, and does not mark the organization deleted. Reopen cancels a pending request. Export and deletion-request posts require CSRF. Staff operators can later mark the closing tenant deleted after that pending request; rows remain. Record/file export now exists. Staged purge remains E24, so US-06-02 stays unchecked. Verified locally: `check.sh` exit 0, Pytest 124 passed, Vitest 13 passed; `e2e.sh` Playwright 5 passed including export, deletion request after close, and revoked-member 404 without settings forms; browser close, export-required deletion error, pending request with retained rows, and reopen on isolated e2e servers. Later `check.sh` exit 0 and Pytest 134 passed including operator mark-deleted after a pending request.

- [x] **US-06-03 — Enforce tenant boundaries throughout the stack**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E06` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a security engineer, I want to enforce tenant-aware database, cache and job access, so that no tenant can retrieve another tenant's records.

    **Acceptance criteria (all applicable must be verified):**

    - Runtime role cannot bypass applicable RLS.
    - pooled connection, cache, direct ID, list and export negative tests pass for two tenants.

    **Implementation tasks:**

    - [x] **E06-09** — Add tenant-aware foreign keys and constraints; enable RLS on applicable tenant-owned tables with least-privilege runtime role. Evidence: tenancy tables keep `UNIQUE (organization_id, id)`; RLS is enabled and forced; runtime role `businessos_app` is non-owner, non-superuser and `NOBYPASSRLS`. Verified: `check.sh` Pytest 106 passed including catalog constraints, runtime isolation, missing-context fail-closed, foreign writes rejected and user-scoped membership discovery.
    - [x] **E06-10** — Use transaction-scoped tenant context for pooled database connections; reset context safely; use separate migration/admin roles without granting runtime bypass. Evidence: API/runtime connections use `businessos_app`; migrate/seed keep the owner role; request middleware sets `app.user_id`/`app.tenant_id` with `set_config(..., true)` inside a transaction and clears them afterwards. Invitation accept uses a reviewed security-definer lookup. Verified: `check.sh` Pytest 107 passed including connection-reuse reset; `e2e.sh` Playwright 4 passed with the API on the runtime role.
    - [x] **E06-11** — Scope cache keys, file paths, search, logs and background jobs by validated tenant identity. Evidence: `tenant_cache_key`, `tenant_object_key` and `tenant_job_scope` require a validated organization UUID; invite and owner-transfer throttles use tenant cache keys; request logs include the validated organization ID. File storage, search indexes and background jobs are not implemented yet and must use those helpers. Verified: `check.sh` Pytest 110 passed including per-tenant invite throttle isolation and organization ID in request logs.
    - [x] **E06-12** — Write two-tenant fixtures and tests for direct IDs, guessed IDs, lists, joins, exports, connection reuse and cache contamination. Evidence: `tenancy/test_two_tenant.py` covers same-label tenants, direct/guessed IDs, lists, foreign writes, nested membership/invitation IDs, selector mismatch, sequential request reuse, cache keys, invite-throttle isolation, metadata export isolation and deletion-request isolation. Runtime SQL joins of workspace/membership/invitation/deletion-request rows stay inside the bound tenant. `tenancy/test_two_tenant_records.py` covers record direct/guessed IDs, lists, query search, lookup search, record CSV export, file metadata/download, granted organization export, sequential record requests, tenant cache keys, runtime joins of `records_recordlink` and `files_recordattachment`, and import-worker processing that rebinds each tenant. Unbound runtime SQL cannot see import jobs or records. `records_queued_import_job_organizations()` and `tenancy_worker_organization_ids()` return only organization UUIDs so workers can rebind tenant context. Playwright `tests/e2e/specs/tenants.spec.ts` hides the other tenant in the organization list and detail UI. Isolated E06-12 gate is recorded at commit.

## E07 — Permission engine and protected audit foundation

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E03, E06 · **Source:** §13, §17, §20.

**Acceptance / definition of done:** Default deny; builder access does not grant record access; every protected operation is authorized and tested.

- [x] **US-07-01 — Define roles and central authorization**

    **Type:** User story · **Priority:** P0 · **Parent:** `E07` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an organization administrator, I want to assign role policies with consistent authorization, so that every operation has a predictable access decision.

    **Acceptance criteria (all applicable must be verified):**

    - Seeded roles and precedence are explicit.
    - central service defaults to deny across all protected actions.

    **Implementation tasks:**

    - [x] **E07-01** — Create role, role assignment, policy and field permission metadata; seed owner, builder, manager, employee and auditor roles. Evidence: `policy` models `Role`, `RoleAssignment`, `PermissionPolicy` and `FieldPermission` with tenant RLS, composite same-tenant FKs, and seeded system roles. Organization create assigns the owner system role; invitation accept and membership role changes keep owner/employee assignments in sync. Owner and builder default policies do not grant record access. Field permission rows store a field UUID until E09 adds entity field FKs. Runtime grants are reapplied after migrate so `django_session` exists before the API connects as `businessos_app`. Verified: `check.sh` exit 0, Pytest 157 passed including policy seed, duplicate key, two-tenant RLS isolation and foreign-role assignment rejection; `scan.sh` exit 0; `e2e.sh` Playwright 5 passed.
    - [x] **E07-02** — Define role precedence and explicit allow/deny resolution across organization, workspace, application, entity, record, field and workflow. Evidence: `policy.resolution` combines assigned-role grants with default deny, most-specific matching scope, deny-overrides-allow at that scope, unioned record predicates, and hidden-wins field masks. System role keys are not a privilege ladder; owner and builder still lack implicit record access. Verified: `check.sh` exit 0, Pytest 165 passed including owner/builder record denial, employee own-scope, multi-role union and deny, specific-scope override, workspace/application/record/workflow ID matching, hidden field denial, revoked/foreign/unknown fail-closed and invalid predicate rejection.
    - [x] **E07-03** — Implement central authorization service for CRUD, publish, export, attach, transition, task and support operations. Evidence: `policy.authorization.authorize` default-denies unknown and ungranted catalog actions covering CRUD, publish, export, attach, transition, task and support. `authorize_support` denies operator record access until E07-11. Current organization admin routes call the service through `require_authorized`; an owner membership without the matching grant is 403. Verified: `check.sh` exit 0, Pytest 169 passed including catalog default deny, seeded family allows, support denial and grant-revoked owner PATCH 403; `e2e.sh` Playwright 5 passed. Record, file and workflow HTTP routes are not implemented yet and must call the same service.

- [x] **US-07-02 — Restrict record and field access**

    **Type:** User story · **Priority:** P0 · **Parent:** `E07` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an organization administrator, I want to limit users to permitted records and fields, so that sensitive information cannot be exposed directly or indirectly.

    **Acceptance criteria (all applicable must be verified):**

    - Read masks/write allowlists apply to API, imports and queries.
    - revocation invalidates access and assignment UI reflects effective policy.

    **Implementation tasks:**

    - [x] **E07-04** — Implement record scopes for own, permitted team/department and all permitted records; apply to querysets before pagination/aggregation. Evidence: `policy.record_scope.apply_record_scope` filters tenant querysets before list bounds and before get/update/delete. `own` matches `created_by`; `assigned` unions open workflow-task records and currently matches none until E16; `all` or unrestricted returns the tenant queryset. Employee+manager unions keep own records visible. Manager assigned-only lists stay empty and hide other members' records as 404. Unknown or team/department predicates fail closed. Team/department is not a pilot default ([SECURITY.md](docs/SECURITY.md) §2.2). Revoking the employee role 403s the next record read. Verified: `check.sh` exit 0, Pytest 274 passed including own/assigned/all queryset filters, manager hiding, own+assigned union and revoked-role denial; Vitest 28 passed; OpenAPI matched; `e2e.sh` Playwright 6 passed. US-07-02 stays open for E07-05 field masks and E07-06 query disclosure.
    - [x] **E07-05** — Implement field read masks and write allowlists; reject hidden/restricted fields even in raw API, bulk/import or workflow requests. Evidence: `policy.field_masks` resolves `hidden`/`read`/`write` with hidden-wins and missing-row hide. Record list/get/create/update/delete responses omit unreadable fields. Create, PATCH `changes` and `unsetFieldIds` reject non-writable fields; hidden field IDs are omitted from error payloads. PATCH of a visible field preserves stored hidden values. Field create seeds employee write (or read for read-only/system), manager read and auditor read; owner and builder get no field rows. Import preview mapping lists only writable fields and omits hidden IDs. Import commit revalidates writable mapping and `reject_unwritable_keys`; a field hidden after mapping blocks commit, and a queued job fails and compensates created records. Bulk and workflow request paths are not implemented yet and must call the same helpers. Verified: `check.sh` exit 0, Pytest 276 passed including omitted hidden fields, unnamed hidden writes, read-only rejection, preserved hidden values and revoked field-mask reads; Vitest 28 passed; OpenAPI matched; `e2e.sh` Playwright 6 passed. Later import-mask follow-on: `records/test_import_preview.py` rejects hidden mapping and `records/test_import_jobs.py` rejects commit after a field is hidden. US-07-02 is complete for API, import and query masks.
    - [x] **E07-06** — Define behavior when filters, sorting, formulas, lookup labels or counts reference inaccessible fields; prevent indirect disclosure. Evidence: `POST /organizations/{organizationId}/entities/{entityId}/records/query` requires `record.read` and applies tenant, record-scope and field masks through `query_entity_records`. Hidden-field filter, sort and select return 400 without the field ID. Search ignores hidden searchable values. Counts stay inside tenant and own-scope. `GET .../entities/{entityId}/lookups` omits hidden labels and out-of-scope records; `GET .../lookups/users` returns same-tenant member emails. Formula and group queries are later scope. Owner/builder 403; foreign tenant 404. Verified: `check.sh` exit 0, Pytest 379 passed including `records/test_query_api.py` and `policy/test_permission_matrix.py`; Vitest 48 passed; OpenAPI matched. Import paths now exist and apply the same field masks.
    - [x] **E07-07** — Implement assignment and revocation with cache invalidation and session/membership revalidation. Evidence: owners with `organization.roles.manage` can list seeded roles and assign or revoke them on an active membership through `GET /organizations/{id}/roles`, `GET/POST /organizations/{id}/members/{membershipId}/roles` and `DELETE .../roles/{roleKey}`. Assignment changes bump `policy_revision` and audit `organization.roles.assign` / `organization.roles.revoke`. `authorize` reloads membership and keys a 30-second permission cache by tenant, membership, policy revision and current role IDs, so a revoked role or membership fails on the next request. The last owner role cannot be removed. Verified: `check.sh` exit 0, Pytest 186 passed including builder assign/revoke, member 403, last-owner protection and revoked-membership 404; `e2e.sh` Playwright 5 passed.
    - [x] **E07-08** — Build role assignment and permission matrix UI with confirmation and clear effective-access summaries. Evidence: organization owners see a Policy roles panel on `/organizations/{id}` with seeded role assignment, two-step Review/Confirm/Cancel, assigned-role listing and an effective-access summary. Members do not see the panel. The last owner role cannot be removed, and the API error is shown. Verified: `check.sh` exit 0, Pytest 186 passed, Vitest 16 passed including `policy-roles-panel.test.tsx`; `e2e.sh` Playwright 5 passed including builder assignment and member UI hiding; browser owner assign/cancel/confirm/revoke, last-owner denial, 390×844 confirmation layout, organization list, and member view without Policy roles. Record and field matrices still wait on E07-04/E07-05.
    - Story evidence after import paths: read masks and write allowlists now apply to record API, queries and CSV/XLSX import. Revocation still invalidates the next request. Isolated `check.sh` exit 0, Pytest 563 passed including hidden import mapping, commit rejection after a field is hidden, and queued-job compensation; Vitest 104 passed; OpenAPI matched. Bulk and workflow field writes remain later.

- [x] **US-07-03 — Audit protected actions and support access**

    **Type:** User story · **Priority:** P0 · **Parent:** `E07` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an auditor, I want to inspect trustworthy activity history and scoped support actions, so that privileged changes are accountable.

    **Acceptance criteria (all applicable must be verified):**

    - Audit events include actor/target/reason and are protected/redacted.
    - support grants expire and negative authorization tests cover seeded roles.

    **Implementation tasks:**

    - [x] **E07-09** — Implement audit event contract: tenant, actor, target, event, time, request ID, safe before/after details and reason. Evidence: `audit.AuditEvent` stores tenant, actor, target, event, time, request ID, redacted before/after details and reason. `append_audit_event` writes those rows in the same transaction as current organization settings, invitation, membership, transfer, close, export, deletion-request and reopen mutations. Runtime role is granted SELECT and INSERT only; FORCE RLS hides rows without tenant context. Verified: `check.sh` exit 0, Pytest 173 passed including contract fields, secret redaction, settings-update request ID, two-tenant isolation and runtime UPDATE/DELETE denial; `e2e.sh` Playwright 5 passed.
    - [x] **E07-10** — Protect audit storage from normal modification/deletion; restrict audit reads and redact sensitive values. Evidence: `AuditEvent.save`/`delete` reject changes; runtime role has SELECT/INSERT only. `GET /organizations/{id}/audit-events` requires `audit.read`, hides foreign tenants with 404, and reapplies secret redaction. Owner and employee reads return 403. Verified: `check.sh` exit 0, Pytest 175 passed including auditor read, owner/employee denial, foreign 404, model immutability and runtime UPDATE/DELETE denial; `e2e.sh` Playwright 5 passed.
    - [x] **E07-11** — Add controlled support access procedure with scoped time limit, reason, explicit authorization and audit; no blanket impersonation. Evidence: `policy.SupportGrant` is a tenant-scoped, FORCE RLS table. An MFA operator requests a 5–120 minute grant with reason and `members` or `records` scope after reauthentication. An owner with `support.grant.approve` approves; the operator session stays the operator and does not become a membership. `GET /operator/organizations/{id}/support-view` returns the member directory only with an unexpired grant, denies and audits otherwise. Members-scope grants cannot authorize `support.records.read`. Verified: `check.sh` exit 0, Pytest 181 passed including deny-without-grant audit, pending denial, approval, expiry, revoke, member 403, foreign 404, records-scope gate and two-tenant RLS isolation; `e2e.sh` Playwright 5 passed. Record HTTP routes are not implemented yet and must call `authorize_support`.
    - [x] **E07-12** — Create a permission test matrix spanning every API surface and each seeded role; test negative paths before adding real data. Evidence: `policy/test_permission_matrix.py` assigns owner, builder, manager, employee and auditor, then asserts `authorize` family allows and HTTP outcomes for current organization, member, invitation, lifecycle, export, audit, support, operator and application routes. Member reads succeed for every seeded role; owner admin routes deny the other roles; only builder can configure applications; only auditor reads audit events; strangers and foreign tenants get 404; anonymous callers get 401; revoked memberships lose access; operators without a grant cannot use support-view. Record, file and workflow routes are not implemented yet and must extend this matrix. Verified: `check.sh` exit 0, Pytest 202 passed; `e2e.sh` Playwright 5 passed.

- [ ] **GATE-B** — Review all applicable acceptance criteria, attach evidence, document unresolved blockers and approve this stage before dependent production rollout.

---

# Stage C — Dynamic application and data engine

**Indicative timing:** Weeks 7–13 (illustrative). **Exit:** A new entity runs through generic CRUD with validated schema and tenant-safe queries.

## E08 — Application metadata and publication lifecycle

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E03, E06, E07 · **Source:** §6, §17, §19.

**Acceptance / definition of done:** A draft can be edited without affecting a published app; publication is atomic and invalid dependencies block it.

- [x] **US-08-01 — Create and organize an application**

    **Type:** User story · **Priority:** P0 · **Parent:** `E08` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to create an application and configure its entities and navigation, so that users can access a coherent business tool.

    **Acceptance criteria (all applicable must be verified):**

    - App and menu metadata are tenant-scoped.
    - detaching a referenced entity is blocked or handled by explicit dependency policy.

    **Implementation tasks:**

    - [x] **E08-01** — Create application, navigation, application version and draft metadata models with tenant ownership. Evidence: `applications` models `Application`, `ApplicationVersion` and `NavigationItem` with tenant RLS, composite same-tenant FKs, unique org slug, draft revision, and an active-version pointer that must belong to the same application. Published versions are immutable; runtime has SELECT/INSERT only on version rows. Navigation stores entity/view UUIDs until E09/E15. Remaining E07 record-scope tasks stay open until record APIs exist. Verified: `check.sh` exit 0, Pytest 195 passed including draft isolation, duplicate slug, foreign workspace rejection, version immutability, navigation order uniqueness and two-tenant RLS; `e2e.sh` Playwright 5 passed.
    - [x] **E08-02** — Implement create blank app, update name/description/icon and application list/detail. Evidence: builders with `application.configure` can `GET/POST /organizations/{id}/applications` and `GET/PATCH /organizations/{id}/applications/{applicationId}`. Create stores a blank draft on the default workspace; updates require `expectedDraftRevision` and change name, description or icon. Owner, employee, manager and auditor receive 403; foreign tenants and missing applications return 404; duplicate slugs and stale draft revisions return 409. Closing an organization still allows reads and rejects writes. Mutations audit `application.create` and `application.update`. Verified: `check.sh` exit 0, Pytest 202 passed, Vitest 16 passed, OpenAPI matched; `e2e.sh` Playwright 5 passed.
    - [x] **E08-03** — Implement application menu items and ordering with entity/view references. Evidence: builders with `application.configure` can `GET/POST /organizations/{id}/applications/{applicationId}/navigation`, `PATCH/DELETE .../navigation/{itemId}` and `POST .../navigation/reorder`. Items store label, unique order and optional entity/view UUIDs until E09/E15. Mutations require `expectedDraftRevision` and bump the application draft revision. Duplicate order returns 409 `UNIQUE_CONFLICT`; stale drafts return 409 `DRAFT_REVISION_CONFLICT`; incomplete reorder lists return 400. Owner access is 403; foreign applications return 404. Verified: `check.sh` exit 0, Pytest 205 passed, Vitest 16 passed, OpenAPI matched; `e2e.sh` Playwright 5 passed. Entity existence checks wait on E09. After E08-04, navigation create/update require an active entity on the same application; view UUIDs still wait on E15.
    - [x] **E08-04** — Implement attach/detach entity metadata and validate dependency impact before removal. Evidence: builders with `application.configure` can `GET/POST /organizations/{id}/applications/{applicationId}/entities`, `GET/PATCH/DELETE .../entities/{entityId}` and `GET .../entities/{entityId}/dependencies`. Attach creates an active entity, optional alias from name, bumps the application draft revision and audits `application.entity.attach`. PATCH updates name and bumps entity and application draft revisions. Detach archives the entity; archived aliases stay reserved; navigation references block with 409 `DEPENDENCY_EXISTS`. Dependencies report navigation items, non-archived fields and empty forms/views/workflows. Owner/employee 403; foreign/missing 404; duplicate alias 409 `UNIQUE_CONFLICT`; stale draft 409 `DRAFT_REVISION_CONFLICT`. Closing organizations stay readable and reject writes. E2E token scraping now keys verification and invitation secrets by recipient email. Verified: `check.sh` exit 0, Pytest 229 passed, Vitest 19 passed, OpenAPI matched; `e2e.sh` Playwright 5 passed. After E15, navigation view IDs must reference an active view, and published runtime uses those frozen menu targets. US-08-01 is complete.

- [x] **US-08-02 — Publish versioned applications**

    **Type:** User story · **Priority:** P0 · **Parent:** `E08` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to validate and publish a draft without disrupting existing users, so that production runs a stable configuration.

    **Acceptance criteria (all applicable must be verified):**

    - Invalid drafts cannot publish.
    - successful publication is atomic and conflicting revisions fail.
    - unpublish/archive preserve history per policy.

    **Implementation tasks:**

    - [x] **E08-05** — Define immutable published snapshot structure and version identifiers; keep draft revisions distinct from published runtime. Evidence: published `ApplicationVersion` rows require manifest format version 1 with application/version UUIDs, entity/form/view/workflow/rule version lists and navigation entries. `contracts/application-manifest.v1.json` is the shared fixture; Python validates it and TypeScript checks the same keys. Checksums are SHA-256 of canonical JSON. Draft application or navigation edits do not rewrite a published manifest. Verified: `check.sh` exit 0, Pytest 208 passed, Vitest 17 passed including `application-manifest.test.ts`; `e2e.sh` Playwright 5 passed. Publish APIs remain E08-07.
    - [x] **E08-06** — Implement draft validation across entities, fields, views, forms, rules, workflows and permissions; report actionable errors. Evidence: builders with `application.configure` can `POST /organizations/{organizationId}/applications/{applicationId}/validate`. `applications.validation.validate_application_draft` checks active entities, field schemas, choice options, seeded field permissions, field-rule documents and recursive cycles, lookup targets and navigation entity references. Navigation `targetViewId` values report `NAVIGATION_VIEW_MISSING` until E15 view tables exist; form and workflow metadata wait on E14/E16. Validate never publishes and never changes `activeVersionId` or `draftRevision`. Issues use safe paths, codes and messages, capped at 100. Owner/employee 403; missing/foreign 404; CSRF/auth required. Verified: `check.sh` exit 0, Pytest 385 passed including `applications/test_validate_api.py` and `policy/test_permission_matrix.py`; Vitest 48 passed; OpenAPI matched. US-08-02 stays open until E08-07/E08-08.
    - [x] **E08-07** — Implement atomic publish API with expected draft revision to prevent concurrent publication conflicts. Evidence: builders with `application.publish` can `POST /organizations/{organizationId}/applications/{applicationId}/publish` with `expectedDraftRevision`. Publish locks the application, revalidates the draft, freezes entity schema versions and a format-version-1 manifest, then atomically sets `status=published` and `activeVersionId`. Invalid drafts return 400 `DRAFT_INVALID` with issues and create no version. Stale revisions return 409 `DRAFT_REVISION_CONFLICT`. Retrying the same draft revision returns the existing version. Concurrent publishes of one revision create one version. Draft name edits after publish do not rewrite the manifest. Navigation entries may freeze `entityId` until E15 views exist. Owner/employee 403; missing/foreign 404. Form/view/workflow versions stay empty until E14–E16. Outbox dispatch waits on E19. Verified: `check.sh` exit 0, Pytest 389 passed including `applications/test_publish_api.py`; Vitest 48 passed; OpenAPI matched. US-08-02 stays open until E08-08.
    - [x] **E08-08** — Implement unpublish, republish and archive transitions; preserve historical records and active workflow visibility according to policy. Evidence: builders with `application.publish` can `POST /organizations/{organizationId}/applications/{applicationId}/unpublish`, `/republish` and `/archive` with `expectedDraftRevision`. Unpublish moves a published application to `unpublished` and keeps `activeVersionId`. Archive accepts draft, published or unpublished applications and preserves any published version. Historical record get/list/query remain available; unpublished and archived applications reject record writes with 400 `VALIDATION_FAILED`. Republish restores the preserved version only when `sourceDraftRevision` still matches the draft revision; later draft edits must publish a new version. Invalid transitions return 400; stale revisions return 409 `DRAFT_REVISION_CONFLICT`. Owner/employee 403; missing/foreign 404; CSRF/auth required. Lifecycle events are audited. Workflow task visibility waits on E16. Runtime unpublished-configuration access remains T23/E08-10/E14. Verified: `check.sh` exit 0, Pytest 392 passed including `applications/test_lifecycle_api.py`; Vitest 48 passed; OpenAPI matched.

- [x] **US-08-03 — Preview and recover application versions**

    **Type:** User story · **Priority:** P0 · **Parent:** `E08` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to preview and roll back compatible configurations safely, so that experimentation cannot mutate production data.

    **Acceptance criteria (all applicable must be verified):**

    - Preview isolation and version history work.
    - compatible rollback is controlled and unpublished/unauthorized access tests pass.

    **Implementation tasks:**

    - [x] **E08-09** — Build simple assisted Studio UI for application setup, version history, preview and publish; no advanced canvas required for pilot. Evidence: builders can `GET /organizations/{organizationId}/applications/{applicationId}/versions` with `application.configure`. The Studio page edits application name/description, adds draft navigation, shows a configuration-only draft preview that does not load live records, validates, publishes, unpublishes, republishes, archives and lists version history. Archived applications disable draft edits. Owner/employee 403 on version history; missing/foreign 404. Preview isolation remains E08-10. Verified: `check.sh` exit 0, Pytest 394 passed including `applications/test_versions_api.py`; Vitest 49 passed including `application-detail.test.tsx`; OpenAPI matched. Browser: saved description, added menu Requests → Purchase request, validated, published, unpublished, republished, entity editor still loaded, list showed published status, 390×844 layout usable, keyboard Validate draft showed “Draft is valid.” US-08-03 stays open until E08-10 through E08-12.
    - [x] **E08-10** — Isolate previews using synthetic/test data or explicit authorized read-only mode; never mutate live records implicitly. Evidence: builders with `application.configure` can `GET /organizations/{organizationId}/applications/{applicationId}/preview`. Default `mode=synthetic` returns draft fields with type-correct sample values and empty records, and does not query or change live records. Explicit `mode=live` also requires `record.read`, returns scoped field-masked records, and stays read-only. Configuration-only builders receive 403 on live preview. POST preview returns 405. `contracts/application-preview.v1.json` matches Python and TypeScript fixtures. Studio loads synthetic preview first and offers live preview only as an explicit action. Owner/employee 403 on synthetic; missing/foreign 404. Verified: `check.sh` exit 0, Pytest 398 passed including `applications/test_preview_api.py`; Vitest 51 passed including `application-detail.test.tsx` and `application-preview.test.ts`; OpenAPI matched. Browser: synthetic preview showed `Title · text · Sample text` and `Amount · currency · 1.00`; live preview for the configuration-only builder showed “Live preview requires record read access.” and left synthetic samples in place; keyboard Enter on Preview live records kept that denial; validate still reported “Draft is valid.”; entity editor and applications list still loaded; 390×844 preview layout usable. US-08-03 stays open until E08-11/E08-12.
    - [x] **E08-11** — Define rollback as controlled republishing of a compatible snapshot, not blind schema reversal. Evidence: builders with `application.publish` can `POST /organizations/{organizationId}/applications/{applicationId}/rollback` with `expectedDraftRevision` and `versionId`. Compatible rollback republishes an older snapshot, restores entity `activeVersionId` pointers, and leaves stored records and published checksums unchanged. Incompatible live records return 400 `VALIDATION_FAILED` with “Rollback is incompatible with current records.” and keep the current published pointer. Owner/employee 403; missing/foreign 404; stale revision 409 `DRAFT_REVISION_CONFLICT`; anonymous 401. `contracts/application-rollback.v1.json` matches Python and TypeScript fixtures. Studio shows “Roll back to version N” for non-active versions. Verified: `check.sh` exit 0, Pytest 402 passed including `applications/test_rollback_api.py`; Vitest 53 passed including `application-detail.test.tsx` and `application-rollback.test.ts`; OpenAPI matched. Browser: renamed Title to Request title, unpublished, published version 2, rolled back to version 1 (“Rolled back to version 1.”), then rolled forward to version 2; validate still reported “Draft is valid.”; entity editor still showed Request title; applications list showed published; 390×844 rollback control usable. US-08-03 stays open until E08-12.
    - [x] **E08-12** — Test invalid references, concurrent publish, unauthorized access, draft visibility and existing live behavior. Evidence: `applications/test_publication_behavior.py` rejects choice fields without options and missing view navigation with 400 `DRAFT_INVALID`, leaves the live published pointer and existing records unchanged, keeps a newly added draft field out of live record writes, hides draft preview and field lists from employees, preserves records across draft rename/unpublish/compatible rollback, and requires the restored `schemaVersionId` after rollback. Concurrent publish still creates one version in `applications/test_publish_api.py`. Unauthorized publish/unpublish/rollback/preview/versions return 403; missing/foreign 404; anonymous 401. Verified: `check.sh` exit 0, Pytest 406 passed including `applications/test_publication_behavior.py` and concurrent publish; Vitest 53 passed; OpenAPI matched.

## E09 — Entity and field metadata builder

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E08 · **Source:** §7, §16–17.

**Acceptance / definition of done:** Supported entities and field types can be configured without new code; metadata rejects invalid definitions.

- [x] **US-09-01 — Define entity and field metadata**

    **Type:** User story · **Priority:** P0 · **Parent:** `E09` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to create stable entities and reusable field definitions, so that business schemas are configurable rather than hardcoded.

    **Acceptance criteria (all applicable must be verified):**

    - Entity/field IDs are immutable, aliases tenant-scoped and field configuration follows the documented contract.

    **Implementation tasks:**

    - [x] **E09-01** — Implement entity and entity version schemas; generate immutable entity/field IDs and tenant-scoped unique aliases. Evidence: `entities` models `Entity`, `EntityVersion` and `EntityField` with UUID identities, application-scoped unique aliases, tenant RLS and composite same-tenant FKs. Archived aliases stay reserved. Published entity versions are immutable; runtime has SELECT/INSERT only. Field configuration columns wait on E09-02. E08-04 attach/detach APIs now exist. Verified: `check.sh` exit 0, Pytest 218 passed including stable IDs, alias uniqueness, version immutability, foreign application rejection and two-tenant RLS; `e2e.sh` Playwright 5 passed.
    - [x] **E09-02** — Implement field metadata contract for label, description, type, required, unique, read-only, searchable, indexed, defaults, validation and status. Evidence: `EntityField` stores label, description, supported type, required/unique/read-only/searchable/indexed flags, JSON default, validation list, configuration object and active/deprecated/archived status. Invalid types, empty labels, non-list validation and unique multiline/choice/attachment fields are rejected. Shared fixture `contracts/field-definition.v1.json` is checked in Python and TypeScript. Type-specific option and lookup rules exist after E09-06 and E09-07. Verified: `check.sh` exit 0, Pytest 221 passed, Vitest 18 passed; `e2e.sh` Playwright 5 passed.

- [x] **US-09-02 — Configure common field types**

    **Type:** User story · **Priority:** P0 · **Parent:** `E09` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to add text, numeric, date and choice fields, so that I can model everyday business data.

    **Acceptance criteria (all applicable must be verified):**

    - Each supported type accepts valid options and rejects invalid definitions.
    - precision, timezone and stable choice ID semantics are explicit.

    **Implementation tasks:**

    - [x] **E09-03** — Implement text family: single-line, multiline, email, URL and phone with length/format constraints. Evidence: `entities.text_fields` normalizes `minLength`, `maxLength` and `trim` for `text`, `multiline`, `email`, `url` and `phone`. Defaults are text 200/500, multiline 5000/20000 with trim off, email 254, URL 2048 and phone 32. Unknown keys, inverted lengths, oversized maxima, non-string values, blank required text, invalid emails, non-http URLs and invalid phones are rejected. `EntityField.clean()` and `save()` persist the normalized configuration so `objects.create` cannot skip validation. Shared fixture `contracts/text-field-family.v1.json` is checked in Python and TypeScript. Record write APIs remain later E10 work. Verified: `check.sh` exit 0, Pytest 225 passed, Vitest 19 passed, OpenAPI matched; `e2e.sh` Playwright 5 passed.
    - [x] **E09-04** — Implement numeric family: integer, decimal, currency and percentage with precision, scale and range definitions. Evidence: `entities.numeric_fields` normalizes integer `minValue`/`maxValue` and decimal/currency/percentage `precision`, `scale` and optional bounds. Defaults are decimal/currency precision 18 scale 2, percentage precision 7 scale 2, and currency `INR`. Integers accept JSON integers only within the safe ±(2^53−1) range and reject floats, numeric strings and booleans. Decimal, currency and percentage accept canonical decimal strings, pad to the field scale, and reject JSON numbers and excess scale. Unknown keys, inverted bounds, invalid currency codes and invalid defaults are rejected. `EntityField.clean()` and `save()` persist the normalized configuration. Shared fixture `contracts/numeric-field-family.v1.json` is checked in Python and TypeScript. Record write APIs remain later E10 work. Verified: `check.sh` exit 0, Pytest 233 passed, Vitest 20 passed, OpenAPI matched; `e2e.sh` Playwright 5 passed. US-09-02 stays open.
    - [x] **E09-05** — Implement date, time and datetime metadata; define date-only versus tenant timezone/UTC timestamp behavior. Evidence: `entities.date_fields` stores date as `YYYY-MM-DD` with no timezone conversion, time as `HH:MM:SS` with no date, and datetime as UTC RFC 3339. Naive datetimes and date-only strings with a time component are rejected. Offset datetimes canonicalize to UTC. Tenant timezone is used only for datetime display, for example `2027-01-15T00:00:00Z` in `Asia/Kolkata` is `2027-01-15T05:30:00+05:30`. Optional `minDate`/`maxDate`, `minTime`/`maxTime` and `minDateTime`/`maxDateTime` bounds are enforced. `EntityField.clean()` and `save()` persist the normalized configuration. Shared fixture `contracts/date-field-family.v1.json` is checked in Python and TypeScript. Record write APIs remain later E10 work. Verified: `check.sh` exit 0, Pytest 237 passed, Vitest 21 passed, OpenAPI matched; `e2e.sh` Playwright 5 passed. US-09-02 stays open.
    - [x] **E09-06** — Implement dropdown, radio, checkbox group, multi-select and boolean/toggle fields with stable option IDs. Evidence: `entities.EntityFieldOption` stores tenant-owned choice options with stable UUIDs, labels, sort order and active/archived status. FORCE RLS, composite same-tenant FKs and runtime grants apply. Labels can change without changing IDs; archived labels stay reserved. Dropdown/radio values are option UUID strings, never labels. Checkbox group and multi-select values are unique option UUID lists; empty lists stay distinct from null. Boolean fields accept JSON booleans only. `EntityField.clean()` and `save()` reject extra configuration keys and incompatible defaults. Shared fixture `contracts/choice-field-family.v1.json` is checked in Python and TypeScript. Field/option HTTP APIs and record writes remain later work. Verified: `check.sh` exit 0, Pytest 241 passed, Vitest 22 passed, OpenAPI matched; `e2e.sh` Playwright 5 passed.

- [x] **US-09-03 — Configure lookups, system fields and attachments**

    **Type:** User story · **Priority:** P0 · **Parent:** `E09` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to use reference, generated and file fields with valid defaults, so that my schema captures linked records and system metadata safely.

    **Acceptance criteria (all applicable must be verified):**

    - Lookup targets, generated fields, file limits and type-specific defaults are validated.
    - customer writes cannot set protected system fields.

    **Implementation tasks:**

    - [x] **E09-07** — Implement user/record lookup definitions and allowed target entity constraints. Evidence: `entities.lookup_fields` stores user lookups with empty configuration and record lookups with `targetEntityId`. Targets must be active entities on the same application and organization. Foreign-tenant, other-application, archived and missing targets are rejected. User lookup defaults must be active organization members. Lookup values are UUID strings, never labels. Record existence checks wait on E10. `EntityField.clean()` and `save()` persist the normalized configuration. Shared fixture `contracts/lookup-field-family.v1.json` is checked in Python and TypeScript. Verified: `check.sh` exit 0, Pytest 244 passed, Vitest 23 passed, OpenAPI matched; `e2e.sh` Playwright 5 passed. US-09-03 stays open.
    - [x] **E09-08** — Implement server-controlled system fields: IDs, created/updated dates, actors, auto-number and workflow status. Evidence: `entities.system_fields` adds `record_id`, `created_at`, `updated_at`, `created_by`, `updated_by`, `auto_number` and `workflow_status`. These fields must be read-only, cannot have client defaults, and reject client-supplied values. `record_id` and `auto_number` must be unique. Auto-number configuration accepts `prefix` (up to 16 letters, digits, `_` or `-`) and `pad` 0–12, defaulting to empty prefix and pad 4. Other system fields accept no extra configuration keys. Sequence allocation and record write rejection remain E10. Shared fixture `contracts/system-field-family.v1.json` is checked in Python and TypeScript. Verified: `check.sh` exit 0, Pytest 247 passed, Vitest 24 passed, OpenAPI matched; `e2e.sh` Playwright 5 passed. US-09-03 stays open.
    - [x] **E09-09** — Define attachment/image metadata and allowed types/limits; integrate file service E17. Evidence: `entities.attachment_fields` stores `kind` `file` or `image`, `allowedTypes` from the file-service PDF/PNG/JPEG set, `maxFiles` 1–20 and `maxFileBytes` up to `MAX_UPLOAD_BYTES`. Empty configuration normalizes to file kind, PDF/PNG/JPEG, maxFiles 5 and the upload size cap. Image kind rejects PDF. Defaults, unique and searchable are rejected. Builders can `POST .../fields` with `fieldType` `attachment`; invalid image/PDF configuration returns 400. Studio can add an attachment field with kind and max files. Shared fixture `contracts/attachment-field-family.v1.json` is checked in Python and TypeScript. Record attachment writes remain E17-06; form upload remains E14-08. Verified: `check.sh` exit 0, Pytest 510 passed, Vitest 101 passed, OpenAPI matched; `e2e.sh` Playwright 6 passed. Browser: added Photos as an image attachment with max files 3, unique and searchable controls stayed hidden, empty label showed “Enter a field label.”, and a 375px viewport had no horizontal overflow.
    - [x] **E09-10** — Implement field defaults and type-specific option schemas; reject incompatible configurations. Evidence: `entities.field_schema.validate_field_schema` is the single `EntityField.clean()`/`save()` dispatcher for text, numeric, date, boolean, choice, lookup, system and attachment families. Incompatible defaults such as integer `12` on text, `"5"` on integer, JSON numbers on currency, non-ISO dates, `"true"` on boolean and labels on user lookups are rejected. Attachment fields reject defaults. Choice defaults still require active option UUIDs. Verified: `check.sh` exit 0, Pytest 249 passed, Vitest 24 passed, OpenAPI matched; `e2e.sh` Playwright 5 passed.

- [x] **US-09-04 — Manage field definitions safely**

    **Type:** User story · **Priority:** P0 · **Parent:** `E09` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to edit and retire field definitions using the editor, so that historical data remains readable.

    **Acceptance criteria (all applicable must be verified):**

    - Editing and ordering are supported.
    - archived fields and historical choices are preserved and malformed metadata tests pass.

    **Implementation tasks:**

    - [x] **E09-11** — Build simple entity list/editor and field add/edit/reorder UI; distinguish entity storage metadata from form layout. Evidence: builders with `application.configure` can `GET/POST .../entities/{entityId}/fields`, `GET/PATCH .../fields/{fieldId}`, `POST .../fields/reorder`, and manage choice options with `GET/POST .../fields/{fieldId}/options`, `PATCH .../options/{optionId}` and `POST .../options/reorder`. Field `sort_order` is unique per entity among active/deprecated fields. Create/update/reorder require `expectedDraftRevision` and bump entity and application draft revisions. Alias and type stay immutable after create. Attachment fields can now be created with file-service type and size limits. Owner/employee 403; foreign/missing 404; duplicate alias 409 `UNIQUE_CONFLICT`; stale draft 409 `DRAFT_REVISION_CONFLICT`. Studio screens are `/organizations/{organizationId}/applications`, `.../applications/{applicationId}` and `.../entities/{entityId}`. The entity editor states that the field list is storage schema, not form layout. Unique control ids keep add/edit/option labels distinct. Owner without builder sees a 403 configuration message. Verified: `check.sh` exit 0, Pytest 252 passed, Vitest 27 passed, OpenAPI matched; `e2e.sh` Playwright 6 passed. Browser: owner assigned builder, created Requests / Purchase request, added Title and Amount, renamed Title to Request title, reordered Amount first, added Status dropdown with Closed/Opened options, empty label showed “Enter a field label.”, labels stayed unique, and a 375px viewport had no horizontal overflow. US-09-04 stays open because E09-12 and E09-13 remain.
    - [x] **E09-12** — Implement deprecation/archive flags, alias policy and historical option display without data destruction. Evidence: PATCH `.../fields/{fieldId}` accepts `status` `active` or `deprecated`. DELETE `.../fields/{fieldId}` and DELETE `.../options/{optionId}` archive without deleting rows. Aliases stay unique per entity after archive; option labels stay unique per field after archive. GET field lists return editable `fields` plus `archivedFields`. Archived fields remain readable and reject updates with 404. Archived options stay in field payloads with stable IDs. System fields cannot be deprecated or archived. Form/view/rule dependency blocking waits on E11. Verified: `check.sh` exit 0, Pytest 253 passed, Vitest 27 passed, OpenAPI matched; `e2e.sh` Playwright 6 passed. Browser: deprecated Priority, archived option Closed (ID remained visible), archived Priority into the historical list. US-09-04 stays open because E09-13 remains.
    - [x] **E09-13** — Write tests for malformed metadata, duplicate keys, default/type mismatches, invalid option references and restricted field changes. Evidence: `entities/test_field_metadata.py` rejects empty labels, unknown types, non-list validation, non-object configuration, unknown configuration keys, unique multiline fields, lookup fields without a target, missing draft revision, duplicate aliases, duplicate option labels, empty option labels, options on non-choice fields, empty PATCH bodies and incomplete or duplicate reorder lists. Default/type mismatches such as integer `12` on text, `"5"` on integer, JSON numbers on currency, non-ISO dates, `"true"` on boolean and labels on user lookups return 400 `VALIDATION_FAILED`. Choice defaults reject unknown, foreign-field, label and archived option IDs. PATCH `alias` or `fieldType` returns 400; model saves also reject alias and type changes after create. System fields stay read-only/unique, reject client defaults and cannot be deprecated. Verified: `check.sh` exit 0, Pytest 256 passed, Vitest 27 passed, OpenAPI matched; `e2e.sh` Playwright 6 passed.

## E10 — Dynamic record storage and integrity

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E07, E09 · **Source:** §7, §16–17, §19.

**Acceptance / definition of done:** Generic CRUD persists typed, validated data; concurrency, uniqueness and relationships remain correct under parallel requests.

- [x] **US-10-01 — Create and maintain generic records**

    **Type:** User story · **Priority:** P0 · **Parent:** `E10` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a business user, I want to create, read, edit and delete records using configured fields, so that the same backend supports any permitted entity.

    **Acceptance criteria (all applicable must be verified):**

    - Generic CRUD validates unknown/restricted values and PATCH behavior.
    - canonical representation and decimal-safe values are persisted correctly.

    **Implementation tasks:**

    - [x] **E10-01** — Create entity_records with tenant/entity/schema version, JSONB payload, record version, audit timestamps and soft-delete metadata. Evidence: `records.EntityRecord` stores tenant, entity, pinned schema version, JSONB object payload, monotonic `record_version`, creator/updater, timestamps and `deleted_at`. FORCE RLS, composite same-tenant FKs and runtime grants apply. Schema versions must belong to the same organization and entity. Soft delete keeps the row. Record CRUD APIs remain E10-04. Verified: `check.sh` exit 0, Pytest 260 passed including payload/schema rejection, version constraint, soft-delete persistence and two-tenant RLS; `e2e.sh` Playwright 6 passed. US-10-01 stays open.
    - [x] **E10-02** — Define canonical serialization keyed by immutable field ID; define null, missing, empty string, list and decimal semantics. Evidence: `records.canonical.canonicalize_record_payload` keys payloads by lowercase field UUID, rejects alias keys and unknown IDs, and keeps missing keys absent. JSON `null`, empty string `""` and empty list `[]` stay distinct. Text trim, integer JSON numbers, decimal/currency strings, ISO dates, UTC datetimes, JSON booleans, option/lookup UUID strings and unique multi-select lists are canonicalized with the existing field validators. System and attachment values are rejected on this client payload path. Shared fixture `contracts/record-payload.v1.json` is checked in Python and TypeScript. Authoritative write validation remains E10-03. Verified: `check.sh` exit 0, Pytest 262 passed, Vitest 28 passed, OpenAPI matched; `e2e.sh` Playwright 6 passed. US-10-01 stays open.
    - [x] **E10-03** — Implement authoritative backend field validation/coercion; reject unknown, disallowed and invalid field values. Evidence: `records.validation.validate_record_write` is the backend write validator. Payloads must be objects keyed by field UUID. Unknown, archived, alias, read-only, system and attachment keys are rejected. Required writable fields fail when omitted, null, blank text or empty required multi-select. Type validators keep the existing no-coercion contract: currency JSON numbers and excess scale fail, choice labels fail, archived options fail, user lookups require active members, and record lookups require an existing non-deleted same-tenant target. Snapshot fields are used when the schema version lists them; otherwise live entity fields apply. Field-permission write masks remain E07-05. Persistence and CRUD APIs remain E10-04. Verified: `check.sh` exit 0, Pytest 265 passed including canonical valid writes and unknown/invalid/required/lookup rejection; Vitest 28 passed; OpenAPI matched; `e2e.sh` Playwright 6 passed. US-10-01 stays open.
    - [x] **E10-04** — Implement generic create/read/update/delete service and REST endpoints; never generate arbitrary SQL from user metadata. Evidence: `records.services` creates, lists, reads, fully replaces and soft-deletes records through the ORM. Writes call `validate_record_write` and persist canonical field-ID payloads. Authenticated routes are `GET/POST /api/v1/organizations/{organizationId}/entities/{entityId}/records` and `GET/PATCH/DELETE /api/v1/organizations/{organizationId}/records/{recordId}`. `authorize` default-denies missing `record.*` grants. Owner and configuration-only builder requests are 403. Employee read/update/delete apply seeded `own` scope and hide other members' records as 404. Auditor `all` can read. Foreign tenant IDs are 404. Updates and deletes require `expectedRecordVersion` and return `RECORD_VERSION_CONFLICT` on stale writes. Unknown request keys are rejected. Closed organizations stay readable and reject writes. PATCH merge semantics, defaults and system-field assignment remain E10-05. Field write masks remain E07-05. Assigned/team scopes remain E07-04. Verified: `check.sh` exit 0, Pytest 268 passed including create/read/update/delete, invalid payload rejection, own-scope hiding, auditor read, stale version conflict and closed-org writes; Vitest 28 passed; OpenAPI matched; `e2e.sh` Playwright 6 passed. US-10-01 stays open.
    - [x] **E10-05** — Implement PATCH semantics, server-generated defaults and system field protections. Evidence: create applies configured field defaults when a client omits the key, then validates the complete payload. The server assigns `record_id`, `created_at`, `updated_at`, `created_by` and `updated_by` into the canonical JSONB payload and rejects client writes to those fields. PATCH accepts `changes` and optional `unsetFieldIds`, merges with the stored authorized record, then revalidates the complete writable result. Unchanged fields stay stored. Required fields cannot be unset. Conflicting change/unset keys, full-replacement `data` bodies and system-field writes return 400. Auto-number allocation remains E10-10. Workflow status assignment remains E16. Field write masks remain E07-05. Verified: `check.sh` exit 0, Pytest 269 passed including default application, system-field assignment, PATCH merge/unset, conflict rejection and required unset rejection; Vitest 28 passed; OpenAPI matched; `e2e.sh` Playwright 6 passed. US-10-01 stays open.
    - [x] **E10-06** — Use decimal-safe storage/calculation and validate currency precision and range on the server. Evidence: record writes still reject JSON numbers and excess scale, pad canonical decimal strings, and persist those strings in JSONB. Currency `maxValue`/`minValue`, precision and scale are enforced on create. `entities.numeric_fields.calculate_decimal` adds, subtracts and multiplies with `Decimal`, then revalidates the field scale; `49999.99 + 0.01` is `50000.00`, and `1.25 * 1.25` is rejected at scale 2. Shared fixture `contracts/numeric-field-family.v1.json` includes the calculation cases. Formula fields remain E27. Verified: `check.sh` exit 0, Pytest 270 passed including canonical currency persistence, range rejection and decimal calculation fixtures; Vitest 28 passed; OpenAPI matched; `e2e.sh` Playwright 6 passed. US-10-01 stays open.

- [x] **US-10-02 — Enforce relationships, uniqueness and numbering**

    **Type:** User story · **Priority:** P0 · **Parent:** `E10` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a business user, I want to link records and receive unique values and request numbers, so that duplicate or invalid business references are prevented.

    **Acceptance criteria (all applicable must be verified):**

    - Cross-tenant/invalid links and forbidden deletion/cycles fail.
    - uniqueness and auto-number allocation remain correct under concurrent requests.

    **Implementation tasks:**

    - [x] **E10-07** — Create record_links and tenant-aware relationship constraints; validate source and target record types and allowed cardinality. Evidence: `records.RecordLink` stores same-tenant lookup associations with FORCE RLS, composite FKs to source/target records and entities, and a unique `(organization, source_record, source_field)` cardinality constraint. Create and PATCH rewrite links from validated lookup values; unsetting a lookup removes the link. Targets must be active records of the configured entity. Cross-tenant and wrong-entity targets return 400, and a raw cross-tenant insert fails the composite FK. JSONB still stores the lookup UUID as a denormalized copy; API assembly from links can follow. Lookup deletion restrict/cycles remain E10-08. Verified: `check.sh` exit 0, Pytest 278 passed including persisted links, wrong-type/foreign rejection, unset cleanup, single-target uniqueness and cross-tenant FK rejection; Vitest 28 passed; OpenAPI matched; `e2e.sh` Playwright 6 passed. US-10-02 stays open.
    - [x] **E10-08** — Implement lookup deletion behavior (restrict by default or explicit approved policy), circular reference checks and missing-target display. Evidence: lookup delete policy defaults to `restrict`; `cascade` and other policies are rejected until approved. Soft-deleting a record that still has incoming links from active sources returns 409 `DEPENDENCY_EXISTS`. Source soft-delete removes outgoing links. Create/PATCH reject self-links and cycles. Record responses include `lookups` with `recordId` and `missing`; unauthorized, deleted or absent targets set `missing` without leaking target values. Verified: `check.sh` exit 0, Pytest 281 passed including restrict, cycle rejection, missing-target display and cascade-policy rejection; Vitest 28 passed; OpenAPI matched; `e2e.sh` Playwright 6 passed. US-10-02 stays open for E10-09/E10-10.
    - [x] **E10-09** — Create record_unique_values or equivalent transactional uniqueness enforcement with normalization and defined null/deleted-record semantics. Evidence: `records.RecordUniqueValue` stores same-tenant reservations keyed by organization, entity, field and canonical value, with FORCE RLS and composite FKs. Create/PATCH reserve non-null, non-missing unique values after canonicalization. Missing, JSON null and optional blank text skip reservation. Text uniqueness is trim-only and case-sensitive; decimal/currency use field-scale strings; option/lookup/record-id values use UUID text. Duplicate writes return 409 `UNIQUE_CONFLICT` without leaking the conflicting value. Soft delete releases reservations in the same transaction so the value can be reused; restore remains E10-14. Auto-number allocation remains E10-10. Verified: `check.sh` exit 0, Pytest 289 passed including sequential duplicates, null/blank skip, delete release, two-tenant reuse, mismatched-entity FK rejection and concurrent duplicate one-success; Vitest 28 passed; OpenAPI matched; `e2e.sh` Playwright 6 passed. US-10-02 stays open for E10-10.
    - [x] **E10-10** — Implement atomic auto-number sequence allocation and clarify whether gaps are permitted. Evidence: `records.RecordSequence` stores one same-tenant counter per entity auto-number field with FORCE RLS and composite FKs. Create locks the sequence row, allocates `next_value`, increments it, writes the formatted `prefix`/`pad` string, and reserves uniqueness. Allocation never uses `MAX()+1`. The increment lives in the same record transaction, so a rolled-back create does not consume a number. Committed numbers are never reused after soft delete. Gaps are permitted if a later operational repair skips a value; they are not created by successful rollback. Client writes to auto-number fields remain rejected, and PATCH preserves the assigned number. Concurrent creates receive distinct numbers. Verified: `check.sh` exit 0, Pytest 293 passed including formatted allocation, update preservation, rollback without consuming a number, no-reuse after delete, FORCE RLS and concurrent distinct allocation; Vitest 28 passed; OpenAPI matched; `e2e.sh` Playwright 6 passed.

- [x] **US-10-03 — Prevent lost updates and recover records**

    **Type:** User story · **Priority:** P0 · **Parent:** `E10` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a business user, I want to receive conflict feedback and recover deleted records, so that retries and concurrent changes do not silently destroy data.

    **Acceptance criteria (all applicable must be verified):**

    - Stale versions and incompatible idempotency replay fail.
    - revisions and restore rules work.
    - concurrency and rollback tests pass.

    **Implementation tasks:**

    - [x] **E10-11** — Implement optimistic concurrency using expected record version or ETag; return a documented conflict response without lost updates. Evidence: record GET/create/PATCH/DELETE responses include `ETag: "record-<version>"`. PATCH and DELETE accept `expectedRecordVersion` or `If-Match: "record-<version>"`. Missing both, a malformed If-Match, or a body/header mismatch returns 400. Stale versions return 409 `RECORD_VERSION_CONFLICT` and leave the stored record unchanged. Concurrent updates with the same expected version allow one 200 and one 409, and the stored title matches the winner. Verified: `check.sh` exit 0, Pytest 295 passed including ETag/If-Match, stale no-overwrite and concurrent update one-success; Vitest 28 passed; OpenAPI matched after making body version optional when If-Match is present; `e2e.sh` Playwright 6 passed. US-10-03 stays open for E10-12 through E10-15.
    - [x] **E10-12** — Implement idempotency key contract for create/retry-sensitive mutations; reject reuse with incompatible payloads. Evidence: record create requires `Idempotency-Key` matching `^[A-Za-z0-9._-]{8,128}$`. Missing or invalid keys return 400 `VALIDATION_FAILED`. Receipts in `records_idempotencyreceipt` are scoped by tenant, actor, `record.create` and key, store a request hash, and expire after 7 days. Same key and payload replay the authorized current record without a second create, auto-number or audit event. Same key with a different payload returns 409 `IDEMPOTENCY_KEY_REUSED` and leaves the original record unchanged. Failed validation does not store a receipt. Replay re-checks current authorization and field masks, and a deleted record replay returns 404. FORCE RLS applies. Concurrent same-key creates return the same record ID. Verified: `check.sh` exit 0, Pytest 304 passed including missing key, replay, incompatible reuse, failed-create retry, actor/tenant key scope, authorization recheck, deleted-record replay, FORCE RLS and concurrent same-key one-record; Vitest 28 passed; OpenAPI matched after documenting the create header; `e2e.sh` Playwright 6 passed. US-10-03 stays open for E10-13 through E10-15.
    - [x] **E10-13** — Implement revision history with protected snapshots/diffs and safe access; link audit events to mutations. Evidence: `records.RecordRevision` stores append-only snapshots and diffs for create, update and delete. Runtime role has SELECT/INSERT only, FORCE RLS and composite same-tenant FKs. Each mutation writes a revision in the same transaction and links `auditEventId`; audit payloads include `revisionId` without field values. `GET /api/v1/organizations/{organizationId}/records/{recordId}/history` requires `record.read`, applies record scope including deleted rows, and re-applies current field masks to snapshots and diffs. Hidden field IDs are omitted. Replay of an idempotent create does not append a second revision. Existing records are backfilled at the current version. Verified: `check.sh` exit 0, Pytest 308 passed including masked history, audit linkage, deleted-record history, append-only model/runtime rejection and FORCE RLS; Vitest 28 passed; OpenAPI matched after adding the history route; `e2e.sh` Playwright 6 passed. Restore revisions remain E10-14. US-10-03 stays open for E10-14 and E10-15.
    - [x] **E10-14** — Implement soft deletion, recycle bin, restore validation and purge rules; handle dependent records and uniqueness conflicts on restore. Evidence: soft delete already kept rows and released unique reservations. `GET /api/v1/organizations/{organizationId}/entities/{entityId}/records/deleted` lists scoped recycle-bin records with `deletedAt` and current field masks. `POST /api/v1/organizations/{organizationId}/records/{recordId}/restore` requires `record.delete`, record scope and `expectedRecordVersion` or `If-Match`. Restore revalidates the stored writable payload, lookup targets and unique reservations, then clears `deleted_at`, increments `recordVersion`, rewrites links and unique values, and appends a restore revision plus `record.restore` audit event. Occupied unique values return 409 `UNIQUE_CONFLICT` without leaking the value and leave the record deleted. Restore of a record whose lookup target is still deleted returns 400. Stale versions return 409 `RECORD_VERSION_CONFLICT`. Soft-deleted rows are retained; there is no record purge route, and automatic purge waits on customer-approved retention and tenant offboarding. Verified: `check.sh` exit 0, Pytest 311 passed including recycle-bin listing, uniqueness conflict on restore, lookup-target restore order, two-tenant/scope denial, stale restore and retained deleted rows; Vitest 28 passed; OpenAPI matched after adding the recycle-bin and restore routes; `e2e.sh` Playwright 6 passed. US-10-03 stays open for E10-15.
    - [x] **E10-15** — Test simultaneous creates/updates, invalid lookups, required fields, restricted writes, decimals, timezones and rollback on errors. Evidence: `records/test_integrity.py` covers two simultaneous distinct creates, concurrent updates with one success, omitted required create with no row, missing/foreign/wrong-entity/deleted lookup rejection, hidden-field write rejection, canonical currency strings, date-only persistence under `Asia/Kolkata`, offset datetime canonicalization to UTC, and unique-conflict PATCH rollback of version, reservations and revisions. Existing unique, sequence, concurrency and idempotency race tests remain. Verified: `check.sh` exit 0, Pytest 315 passed; Vitest 28 passed; OpenAPI matched; `e2e.sh` Playwright 6 passed.

## E11 — Schema evolution, dependency graph and migration

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E08, E09, E10 · **Source:** §7, §15–17, §20.

**Acceptance / definition of done:** Safe changes preserve existing data; incompatible changes cannot publish without a validated migration/recovery plan.

- [x] **US-11-01 — Protect field dependencies and historical values**

    **Type:** User story · **Priority:** P0 · **Parent:** `E11` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to rename or retire fields with dependency feedback, so that existing applications and records remain intact.

    **Acceptance criteria (all applicable must be verified):**

    - Referenced fields cannot be removed silently.
    - label and choice changes preserve stored historical values.

    **Implementation tasks:**

    - [x] **E11-01** — Build dependency scanner for field IDs in rules, forms, views, lookup links, workflow guards, permissions and templates. Evidence: builders with `application.configure` can `GET /organizations/{organizationId}/applications/{applicationId}/entities/{entityId}/fields/{fieldId}/dependencies`. The scanner reports non-archived field validation rules, field permission rows, lookup-link IDs and saved-filter IDs that reference the field. Forms, views, workflows and templates are empty until those metadata types exist. Lookup-link and saved-filter entries omit live record IDs and saved-filter names. Owner/employee 403; missing/foreign 404; anonymous 401. `contracts/field-dependencies.v1.json` matches Python and TypeScript fixtures. Archive blocking remains E11-03. Verified: `check.sh` exit 0, Pytest 410 passed including `entities/test_field_dependencies.py`; Vitest 54 passed including `field-dependencies.test.ts`; OpenAPI matched. US-11-01 stays open.
    - [x] **E11-02** — Allow label changes without rewriting stored values; define versioned API alias changes and client compatibility. Evidence: PATCH `.../fields/{fieldId}` can change `label` and keeps field ID, alias and type. Stored record JSONB stays keyed by field ID after rename. Query filters and field-rule references continue to use the same field ID. The published entity snapshot keeps the previous label until the next publish; the older snapshot checksum stays unchanged. Sending `alias` still returns 400. v1 alias policy is `contracts/field-alias-policy.v1.json`: aliases stay immutable after create and clients address fields by UUID. Verified: `check.sh` exit 0, Pytest 412 passed including `entities/test_field_rename.py`; Vitest 55 passed including `field-alias-policy.test.ts`; OpenAPI matched. US-11-01 stays open.
    - [x] **E11-03** — Block removal of referenced fields; expose dependency report and archive option. Evidence: DELETE `.../fields/{fieldId}` archives an unreferenced field and returns 409 `DEPENDENCY_EXISTS` when another field rule, lookup link or saved filter still references it. Default field permission rows do not block archive. `GET .../fields/{fieldId}/dependencies` includes `canArchive`. The Studio entity editor shows the dependency report and disables Archive when `canArchive` is false. Forms, views, workflows and templates remain empty until those metadata types exist. Verified: `check.sh` exit 0, Pytest 413 passed including `entities/test_field_dependencies.py`; Vitest 55 passed including `entity-editor.test.tsx`; OpenAPI matched. Browser: Amount archive stayed disabled because Request title still referenced it; a new Temp note field archived successfully; keyboard Enter/Space on disabled Archive Amount left Amount in place; 390×844 dependency report and disabled archive remained usable. US-11-01 stays open until E11-04.
    - [x] **E11-04** — Implement historical option preservation for removed/renamed choices. Evidence: option label PATCH keeps the option UUID. DELETE archives the option without deleting the row. Existing records keep the stored option UUID after rename or archive. New creates with an archived option ID return 400. PATCH of another field succeeds and retains the historical archived option. Query filters accept archived option IDs. `entities/test_choice_fields.py` allows a previously stored archived option ID and still rejects new archived values. Verified: `check.sh` exit 0, Pytest 414 passed including `records/test_historical_options.py`; Vitest 55 passed; OpenAPI matched.

- [x] **US-11-02 — Preview and execute schema migrations**

    **Type:** User story · **Priority:** P0 · **Parent:** `E11` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to see affected records before applying incompatible changes, so that schema changes are controlled and recoverable.

    **Acceptance criteria (all applicable must be verified):**

    - Dry run reports invalid rows and backfill needs.
    - approved migration avoids partially published versions and respects historical schema reads.

    **Implementation tasks:**

    - [x] **E11-05** — Classify schema changes as compatible or migration-required, including type conversion, precision, required/unique and relationship changes. Evidence: builders with `application.configure` can `GET /organizations/{organizationId}/applications/{applicationId}/schema-changes`. The report compares each active entity draft to its published snapshot and returns `compatible`, `migration_required` or `blocked`. Label/display edits, optional field adds, option add/rename/archive and unused field archive are compatible. Type conversion, precision/configuration, required, unique, validation, lookup target and new required fields are `migration_required`. Archive of a still-referenced field is `blocked`. Unpublished applications with no active snapshot report no changes. Owner/employee 403; foreign 404; anonymous 401. `contracts/schema-changes.v1.json` matches Python and TypeScript fixtures. Publish still accepts incompatible drafts; dry-run remains E11-06. Verified: `check.sh` exit 0, Pytest 420 passed including `applications/test_schema_compat.py`; Vitest 56 passed including `schema-changes.test.ts`; OpenAPI matched. US-11-02 stays open.
    - [x] **E11-06** — Implement dry-run migration with impacted record count, invalid rows, suggested backfill and explicit approval. Evidence: builders with `application.configure` can `POST /organizations/{organizationId}/applications/{applicationId}/migrations/preview` with `expectedDraftRevision`. The dry-run scans live records against the draft schema and returns impacted/invalid counts, aggregated issues and suggested backfill without record IDs or stored values. Required-field gaps and unique collisions are reported. `POST .../migrations/{previewId}/approve` records explicit approval and does not publish or rewrite records. Stale drafts return 409. Owner/employee 403; foreign 404; anonymous 401. Previews persist in `applications_schemamigrationpreview` with FORCE RLS. `contracts/migration-preview.v1.json` matches Python and TypeScript fixtures. Execution remains E11-07. Verified: `check.sh` exit 0, Pytest 423 passed including `applications/test_migration_preview.py`; Vitest 57 passed including `migration-preview.test.ts`; OpenAPI matched. US-11-02 stays open.
    - [x] **E11-07** — Implement bounded transactional or resumable migration execution; define concurrency policy and prevent partially published versions. Evidence: builders with `application.publish` can `POST /organizations/{organizationId}/applications/{applicationId}/migrations/{previewId}/execute` with `expectedDraftRevision`. Execution requires an approved preview for the current draft. The service locks the application, then entities by id, then live records by id, re-scans the approved draft, rebuilds unique reservations and publishes in one transaction. Direct publish of `migration_required` or `blocked` drafts returns 409 `MIGRATION_REQUIRED`. Invalid rows return 400 and leave the previous published version in place. Owner/employee 403; missing/foreign 404; anonymous 401. Per-record schema reinterpretation remains E11-08. Verified: `check.sh` exit 0, Pytest 425 passed including `applications/test_migration_execute.py`; Vitest 57 passed; OpenAPI matched. US-11-02 stays open.
    - [x] **E11-08** — Store per-record schema version and interpret historic records correctly; define reads during migration. Evidence: `records.EntityRecord` stores `schema_version_id`. Compatible publish leaves that pointer unchanged. GET/list/query interpret stored values, including archived field IDs, and query items include the stored `schemaVersionId`. `GET /organizations/{organizationId}/entities/{entityId}/schema` returns the current published snapshot for `record.read` or `application.configure`; optional `schemaVersionId` returns a pinned historical snapshot. Current reads overlay live labels where field IDs still exist. Failed migration execution keeps reads on the previous published schema. Successful migration pins live records to the new schema. Writes require the current published schema, retain archived values and pin the record on success. `contracts/historic-schema-read.v1.json` matches Python and TypeScript fixtures. Owner 403; missing/foreign 404; anonymous 401. Verified: `check.sh` exit 0, Pytest 431 passed including `records/test_historic_schema.py`; Vitest 58 passed including `historic-schema-read.test.ts`; OpenAPI matched.

- [ ] **US-11-03 — Recover failed migrations and preserve live workflows**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E11` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a platform operator, I want to review compatibility, migration history and recovery, so that in-flight processes and data survive schema changes.

    **Acceptance criteria (all applicable must be verified):**

    - Incompatible active-workflow changes are blocked.
    - recovery and reconciliation are documented and interruption/concurrent update tests pass.

    **Implementation tasks:**

    - [ ] **E11-09** — Define workflow-instance compatibility and rule/form references when schemas evolve; block changes that invalidate active instances.
    - [x] **E11-10** — Implement rollback/recovery strategy with backup verification and tested restoration; document irreversible transforms. Evidence: failed execute leaves the previous published pointer intact. Builders with `application.configure` can `GET /organizations/{organizationId}/applications/{applicationId}/migrations/recovery` and receive active version, live record and unique reservation counts, schema-pin and unique mismatch counts, `recoverable`, recovery policy and irreversible transform names. The report omits record IDs and stored values. Retry after stored rows satisfy the draft publishes version 2 and pins live records. Compatible rollback after unique enforcement returns 400. Owner/employee 403; missing 404; anonymous 401. Irreversible transforms are documented in `docs/MIGRATION_RECOVERY.md`. `infrastructure/scripts/verify-local-restore.sh` dumped the local synthetic database, restored it into throwaway `businessos_restore_verify`, matched 40 public tables and 14000 records, dump SHA-256 `0430e84a7a67a80924abef13483316ea044d71ae660bee87b2959fc13ba592e2`, then dropped the throwaway database. Process-kill interruption remains X05. Public draft-schema backfill HTTP remains a documented gap. Verified: `check.sh` exit 0, Pytest 434 passed including `applications/test_migration_recovery.py`; Vitest 58 passed; OpenAPI matched. US-11-03 stays open.
    - [x] **E11-11** — Add migration history, actor, progress, failures and reconciliation report. Evidence: execute attempts persist in `applications_schemamigrationrun` with FORCE RLS. Builders with `application.configure` can `GET /organizations/{organizationId}/applications/{applicationId}/migrations/history` and `GET .../migrations/history/{runId}`. Each run records preview, preview/approve/execute actor IDs, status, progress, failure code/message and reconciliation counts. Failed execute leaves a `failed` run with progress 0 after the publish transaction rolls back. A later successful retry is `succeeded` with progress 100. Record IDs and stored values are omitted. Owner/employee 403; missing/foreign 404; anonymous 401. `contracts/migration-history.v1.json` matches Python and TypeScript fixtures. Verified: `check.sh` exit 0, Pytest 437 passed including `applications/test_migration_history.py`; Vitest 59 passed including `migration-history.test.ts`; OpenAPI matched. US-11-03 stays open.
    - [x] **E11-12** — Test rename, archive, failed conversion, new required field, failed publication, concurrent update and recovery after interrupted migration. Evidence: `applications/test_schema_evolution.py` covers label rename with stored values and field-ID queries, archive of an unused optional field while historical values survive later writes, rejected type changes plus failed currency scale conversion that blocks publish and execute, a new required field that needs backfill before a successful migration, failed publication of a choice field without options, concurrent execute and record update that keep one live pointer and consistent schema pins, and an injected interruption after unique rebuild that rolls back to the previous published schema. Record create, update, delete and restore now lock the application, then the entity, then the record so they serialize with migration execute. Field types stay immutable after create; failed conversion is tested by tightening stored `12.50` from scale 2 to 1. Process-kill interruption remains X05. Public draft-schema backfill HTTP remains a documented gap. Verified: `check.sh` exit 0, Pytest 444 passed including `applications/test_schema_evolution.py`; Vitest 59 passed; OpenAPI matched. US-11-03 stays open.

## E12 — Typed query engine, record search and pagination

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E07, E10 · **Source:** §9, §16–19, §28.

**Acceptance / definition of done:** Authorized filters and sorts work predictably on realistic data without exposing restricted records or fields.

- [x] **US-12-01 — Compile authorized dynamic queries**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E12` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a developer, I want to use a typed query compiler with permission-aware filtering, so that customers can query configured fields safely.

    **Acceptance criteria (all applicable must be verified):**

    - Unsupported field/operator/depth inputs fail.
    - parameterized queries apply tenant, record and field restrictions before returning or aggregating data.

    **Implementation tasks:**

    - [x] **E12-01** — Define query AST with allowlisted operators per data type and explicit AND/OR nesting semantics. Evidence: `records.query_ast.parse_query_ast` accepts the v1 `op`/`args` AST, allowlists operators per field query type, requires typed literals with no implicit coercion, and nests `and`/`or` explicitly with two or more children. Shared fixture `contracts/query-ast.v1.json` is checked in Python and TypeScript. Unknown operators, the legacy `operator`/`conditions` shape, currency JSON numbers, range operators on text, and unknown catalog fields are rejected. In-memory evaluation keeps `(A or B) and C` distinct from `A or (B and C)` and treats null/missing comparisons as false. Query compilation, product caps and HTTP query routes remain later E12 tasks. Verified: `check.sh` exit 0, Pytest 320 passed including `records/test_query_ast.py`; Vitest 31 passed including `query-ast.test.ts`; OpenAPI matched. US-12-01 stays open.
    - [x] **E12-02** — Validate field IDs, filter values, sort keys, requested columns, relationship depth and page size. Evidence: `records.query_request.validate_query_request` accepts `filter`, `sort`, `select`, `pageSize`, `cursor` and `relationshipDepth`, defaults omitted `pageSize` to 50, and rejects unknown keys, archived/unknown field IDs, unknown option IDs, more than 3 sort keys, multi-select sort, `pageSize` outside 1–100, relationship depth above 1, text filters longer than 200 characters and `in` lists above 50 values. Shared fixture `contracts/query-request.v1.json` is checked in Python and TypeScript. Signed cursor verification remains E12-05. Query compilation and HTTP routes remain later E12 tasks. Verified: `check.sh` exit 0, Pytest 323 passed including `records/test_query_request.py`; Vitest 32 passed including `query-request.test.ts`; OpenAPI matched. US-12-01 stays open.
    - [x] **E12-03** — Compile queries using ORM/parameterized SQL; prohibit raw customer SQL and unsafe interpolation. Evidence: `records.query_compile.compile_record_query` validates the request, annotates typed JSONB extracts, and compiles allowlisted filters to Django ORM `Q` objects and `KeyTextTransform`/`Cast` lookups. Customer values stay in query parameters; a SQL-like text literal is absent from SQL and present as a bound JSON parameter. Nested `and`/`or`, currency `gte`, `is_null`/`is_missing` and descending sort with nulls last ran against PostgreSQL. Verified: `check.sh` exit 0, Pytest 327 passed including `records/test_query_compile.py`; Vitest 32 passed; OpenAPI matched. Query HTTP routes, policy application and the record-ID sort tie-breaker remain later E12 tasks. US-12-01 stays open.
    - [x] **E12-04** — Apply tenant, record and field policies to search, filter, sorting, count, aggregates and lookup queries before returning results. Evidence: `records.query_services.query_entity_records` authorizes through the caller’s `record.read` decision, bounds the queryset to the organization and `apply_record_scope`, then compiles filters. Counts use that scoped queryset. Hidden-field filter, sort and select are rejected without naming the field ID, and returned `data` is field-masked. Same-label Tenant B rows are excluded. Search, lookup-label and HTTP query routes remain E12-06/E12-07. Verified: `check.sh` exit 0, Pytest 329 passed including `records/test_query_policy.py`; Vitest 32 passed; OpenAPI matched.

- [x] **US-12-02 — Search, sort and save record filters**

    **Type:** User story · **Priority:** P0 · **Parent:** `E12` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a business user, I want to search business records and lookups with predictable pagination, so that I can quickly find authorized information.

    **Acceptance criteria (all applicable must be verified):**

    - Stable tie-breakers prevent duplicate pages.
    - search, lookup labels and saved filters respect ownership, schema versions and permissions.

    **Implementation tasks:**

    - [x] **E12-05** — Define stable sorting with deterministic ID tie-breaker and pagination contract; test duplicates/null ordering. Evidence: compiled queries order requested fields with nulls last and always append ascending record ID. `query_entity_records` returns `items`, `nextCursor`, `hasMore` and authorized `total`. Cursors are signed, expire after 3600 seconds, and bind tenant, actor, policy revision, entity and query fingerprint. Duplicate `Paper` titles page without skip or repeat; missing/null titles sort last; tampered or direction-mismatched cursors raise `ValidationError`. Verified: `check.sh` exit 0, Pytest 332 passed including `records/test_query_pagination.py`; Vitest 32 passed; OpenAPI matched. US-12-02 stays open.
    - [x] **E12-06** — Implement searchable field configuration, text search, typed numeric/date comparisons and option filters. Evidence: field metadata already stores `searchable`. Query requests accept `search` up to 200 characters. `query_entity_records` matches only readable text-family fields with `searchable=true`; unsearchable notes and hidden searchable fields do not match. Authorized queries also filter currency `gte`, date `lt` and dropdown option equality. Shared request fixtures include `search`. Verified: `check.sh` exit 0, Pytest 335 passed including `records/test_query_search.py`; Vitest 32 passed; OpenAPI matched. US-12-02 stays open for lookup search and saved filters.
    - [x] **E12-07** — Implement user/record lookup search with permission-safe labels, pagination and missing/deleted handling. Evidence: `search_user_lookups` returns active same-tenant members with email labels and hides revoked or foreign users as missing. `search_record_lookups` searches readable searchable text labels on scoped target records, pages at most 100, and omits out-of-scope rows. `resolve_record_lookup` marks deleted or out-of-scope targets missing without a label. Substring search uses `KeyTextTransform` rather than JSON containment. Verified: `check.sh` exit 0, Pytest 337 passed including `records/test_query_lookups.py`; Vitest 32 passed; OpenAPI matched. US-12-02 stays open for E12-08.
    - [x] **E12-08** — Add saved filter ownership, validation and version compatibility. Evidence: `records_savedfilter` stores owner-scoped format-version-1 queries with unique owner/name per entity, same-tenant composite FKs and FORCE RLS. `create_saved_filter` validates the query and rejects unreadable field IDs without naming them. `list_saved_filters` and `load_saved_filter` are owner-only. Load revalidates the current schema and rejects archived fields as incompatible. `execute_saved_filter` runs through `query_entity_records`, so own-scope hides peer records and tenant B rows stay out. Owner administration does not grant saved-filter access. Saved-filter HTTP routes remain later work. Verified: `check.sh` exit 0, Pytest 339 passed including `records/test_saved_filters.py`; Vitest 32 passed; OpenAPI matched.

    - [x] **US-12-03 — Bound and benchmark query execution**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E12` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a platform operator, I want to limit expensive queries and measure representative workloads, so that one tenant cannot exhaust shared query resources.

    **Acceptance criteria (all applicable must be verified):**

    - Indexes are justified with query plans.
    - complexity/time/row limits and p95 benchmark evidence are recorded.

    **Implementation tasks:**

    - [x] **E12-09** — Create tenant/entity indexes and justified JSONB/expression indexes; inspect query plans on representative workloads. Evidence: `EXPLAIN (ANALYZE, BUFFERS)` on a synthetic 4,000-row entity showed unindexed title equality scanning `records_active_idx` (3.245 ms, 4,013 hits) and title sort heapsorting all rows (3.302 ms). `records_own_active_idx` covers own-scope listing. Indexed fields get type-matched JSONB, text, integer, `numeric(38,10)` and `pg_trgm` indexes through `records_sync_field_query_indexes`; archive or `indexed=false` drops them. After those indexes, title equality used the expression index (0.264 ms), title sort used the text index (0.122 ms), no-match `contains` used trigram (0.775 ms), and own-scope listing used an index-only scan (0.037 ms). A blanket `jsonb_path_ops` GIN on `data` was unused and not kept. Plans and remaining planner choices are recorded in DATABASE_DESIGN section 7. Verified: `check.sh` exit 0, Pytest 343 passed including `records/test_query_indexes.py`; Vitest 32 passed; OpenAPI matched. US-12-03 stays open for E12-10 and E12-11.
    - [x] **E12-10** — Enforce query complexity, max rows, timeout and rate limits; return safe errors for unsupported queries. Evidence: `records.query_ast` and the TypeScript preview reject depth above 10 and more than 100 nodes while keeping the parser safety bound of 32. Request validation still rejects `pageSize` above 100. `query_entity_records` and record lookup search apply 60 queries per actor/tenant per 60 seconds and a 5-second PostgreSQL statement timeout. Timeouts raise `Query timed out.` without SQL; rate-limit errors omit query text. Verified: `check.sh` exit 0, Pytest 347 passed including `records/test_query_limits.py`; Vitest 33 passed including `query-ast.test.ts`; OpenAPI matched. US-12-03 stays open for E12-11.
    - [x] **E12-11** — Benchmark with seeded representative data and document load, query mix and p95 latency; optimize based on measured evidence. Evidence: `manage.py benchmark_queries` seeded synthetic tenant `query-benchmark` with 10,000 records, five fields and a 60/15/10/10/5 list/equality/range/search/sort mix. First local library run on WSL2 PostgreSQL 16.6, 22 CPUs, warm cache, single process: overall p95 598.397 ms. Profiling showed per-field per-row permission lookups in `mask_record_data`. After batching field access and reusing one readable-field set per page, overall p95 was 28.076 ms, list p95 24.121 ms, search p95 30.339 ms and lookup-search p95 17.237 ms. Environment, mix and p50/p95/p99 are recorded in `docs/QUERY_BENCHMARK.md`. These are library timings, not HTTP or 100k concurrent evidence. Verified: `check.sh` exit 0, Pytest 347 passed including `policy/test_resolution.py`; Vitest 33 passed; OpenAPI matched.

- [ ] **GATE-C** — Review all applicable acceptance criteria, attach evidence, document unresolved blockers and approve this stage before dependent production rollout.

---

# Stage D — Rules, forms and runtime views

**Indicative timing:** Weeks 14–19 (illustrative). **Exit:** Published app renders usable forms and grids from metadata.

## E13 — Shared rule evaluator and validation engine

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E09, E10, E12 · **Source:** §7–10, §11.

**Acceptance / definition of done:** Identical fixtures evaluate consistently in UI and API, with backend authority and no executable customer code.

    - [x] **US-13-01 — Evaluate typed business conditions consistently**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E13` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a developer, I want to use a safe shared expression contract, so that UI previews and backend decisions agree without arbitrary code.

    **Acceptance criteria (all applicable must be verified):**

    - AST and type validation reject invalid inputs.
    - backend and frontend fixtures agree for supported operations and null/date/decimal semantics.

    **Implementation tasks:**

    - [x] **E13-01** — Define versioned typed AST for field references, literals, comparisons, boolean groups and permitted operators. Evidence: `expressions.ast` is the shared v1 node parser; `records.query_ast` re-exports it. Condition documents require `{formatVersion: 1, expression}` with field UUID references, typed literals, `and`/`or`/`not` groups and the same allowlisted operators as queries. `contracts/condition-ast.v1.json` matches `query-ast.v1.json` fields and operators and is checked in Python and TypeScript. Unknown operators, legacy `operator`/`conditions`, unsupported format versions and unknown document keys are rejected. Verified: `check.sh` exit 0, Pytest 353 passed including `expressions/test_condition_ast.py`; Vitest 37 passed including `condition-ast.test.ts`; OpenAPI matched. US-13-01 stays open.
    - [x] **E13-02** — Define semantics for missing/null, type conversion, dates/timezones, decimal comparison and multi-select containment. Evidence: SYSTEM_DESIGN 5.1, 5.2 and 5.2.1 record two-valued null/missing comparisons, no cross-type conversion, date-only comparison without tenant timezone, UTC datetime instants, Decimal money comparison after scale padding, and ordered multi-select equality with `contains` membership. Shared evaluation now canonicalizes stored datetime offsets to UTC so equivalent instants match. `contracts/condition-ast.v1.json` covers empty string/list, `not` of a null comparison, currency padding, date-only equality, datetime offset/UTC equality, multi-select contains and ordered inequality. Verified: `check.sh` exit 0, Pytest 353 passed including `expressions/test_condition_ast.py`; Vitest 37 passed including `condition-ast.test.ts`; OpenAPI matched. US-13-01 stays open.
    - [x] **E13-03** — Implement backend validator for AST structure, types, field existence, reference permissions and size/depth limits. Evidence: `expressions.condition_validate.validate_condition_document` parses format-version-1 conditions against active entity fields, reuses the shared AST type/operator/depth/node checks, and rejects hidden, archived, unknown and foreign field references with `Condition field IDs must match configured fields.` without naming the field ID. Verified: `check.sh` exit 0, Pytest 356 passed including `expressions/test_condition_validate.py`; Vitest 37 passed; OpenAPI matched. US-13-01 stays open.
    - [x] **E13-04** — Implement backend evaluation with allowlisted operations; reject arbitrary JavaScript/Python or eval. Evidence: `evaluate_authorized_condition` validates the document, masks unreadable payload fields, and evaluates only the shared allowlisted AST. A title equality against a masked payload returned true/false as expected; a hidden-field condition and a string expression `payload.title == 'Paper'` were rejected. Expression modules contain no `eval` or `exec`. Verified: `check.sh` exit 0, Pytest 357 passed including `expressions/test_condition_validate.py`; Vitest 37 passed; OpenAPI matched. US-13-01 stays open.
    - [x] **E13-05** — Implement frontend equivalent or constrained preview evaluator; use common fixtures to detect drift. Evidence: `apps/web/src/lib/condition-ast.ts` parses and previews format-version-1 documents with the shared evaluator. `condition-ast.test.ts` checks `contracts/condition-ast.v1.json` for operators, valid/invalid documents, shared ASTs and evaluation results, including null/date/decimal/multi-select cases. Preview rejects a string script expression. Verified: `check.sh` exit 0, Pytest 357 passed; Vitest 38 passed including `condition-ast.test.ts`; OpenAPI matched.

- [x] **US-13-02 — Configure conditional form and workflow rules**

    **Type:** User story · **Priority:** P0 · **Parent:** `E13` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to define conditional validation and visibility through a common editor, so that business constraints are reusable across applications.

    **Acceptance criteria (all applicable must be verified):**

    - Cross-field and conditional rules work.
    - hidden-value policy is explicit and backend enforcement cannot be bypassed.
    - editor validates before publish.

    **Implementation tasks:**

    - [x] **E13-06** — Implement field validation rules for length, range, regex restrictions, conditional required/read-only and cross-field constraints. Evidence: text/multiline configuration accepts a bounded `pattern` (max 200, compiled, nested repeated groups rejected) and record writes use `re.fullmatch`. Length and numeric/date range checks remain on the existing field configuration. Field `validation` accepts `requiredWhen`, `readOnlyWhen` and `constraint` rules with format-version-1 conditions. `validate_record_write` enforces those rules: amount `60000.00` required a finance note, a mismatched pattern `abc` was rejected, and a `readOnlyWhen` change from `ABC` to `XYZ` failed while the unchanged value succeeded. Unsafe pattern `(A+)+` and unknown rule kinds are rejected. Verified: `check.sh` exit 0, Pytest 360 passed including `entities/test_field_rules.py`; Vitest 38 passed; OpenAPI matched. US-13-02 stays open.
    - [x] **E13-07** — Implement form visibility/default rules and document whether hidden values are retained, cleared or rejected; enforce authoritative constraints server-side. Evidence: field `validation` accepts `visibleWhen` and `defaultWhen`. Hidden-value policy retains stored values, rejects writes that set/change/unset a hidden field, and skips defaults and required/`requiredWhen` while hidden. Create applies matching `defaultWhen` only when the field is visible. `defaultWhen` values must match the field type. Verified: `entities/test_field_rules.py` retained a stored note, rejected a hidden write and a hidden unset, applied `Finance review` only above the threshold, and rejected an overlong default; `check.sh` exit 0, Pytest 361 passed; Vitest 38 passed; OpenAPI matched. Form layout visibility remains E14. US-13-02 stays open.
    - [x] **E13-08** — Provide reusable condition editor for form, query and workflow configuration; validate before publish. Evidence: `ConditionEditor` builds format-version-1 documents from clauses, AND/OR groups and negation, and `FieldRulesEditor` on the entity field studio saves `requiredWhen`/`readOnlyWhen`/`visibleWhen`/`defaultWhen`/`constraint` only after `parseConditionDocument` succeeds. Browser: a builder saved Title `requiredWhen` Amount `gt` `50000.00` (`PATCH` 200), an invalid `not-money` literal showed `Decimal condition literals must be decimal strings.` and did not PATCH, and reload restored the saved rule. Verified: `check.sh` exit 0, Pytest 361 passed; Vitest 45 passed including `condition-editor.test.tsx` and `field-rules-editor.test.tsx`; OpenAPI matched. Query, form and workflow screens are not built yet and will reuse the same editor. Publish revalidates saved field-rule documents. Form layout and workflow configuration remain E14/E16.

- [x] **US-13-03 — Reject malformed or excessive expressions**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E13` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a security engineer, I want to enforce evaluator limits and exercise edge cases, so that unsafe expressions cannot consume unbounded resources.

    **Acceptance criteria (all applicable must be verified):**

    - Invalid operators, recursive references and inaccessible fields fail safely.
    - nested logic, null and boundary tests pass.

    **Implementation tasks:**

    - [x] **E13-09** — Add execution caps and clear errors for invalid types, unknown operators, inaccessible fields and recursive references. Evidence: shared AST parse/eval now cap depth 10, 100 nodes, 100 evaluation steps and 50 `in` values. Condition errors name type mismatches (`Condition literals must match the field type.`), unknown operators (`Enter an allowlisted condition operator.`) and inaccessible fields (`Condition field IDs must match configured fields.`). Visibility/default rule cycles are rejected with `Field rules cannot contain recursive references.`; a rule may still read its own field. Record writes stop after 2,000 condition evaluations. Browser: Amount `visibleWhen` Title `eq` `show` saved (`PATCH` 200); Title `visibleWhen` Amount `eq` `0.00` returned 400 and showed the recursive-reference alert; reload kept only the prior Title `requiredWhen`. Verified: `check.sh` exit 0, Pytest 366 passed including `expressions/test_condition_validate.py` and `entities/test_field_rules.py`; Vitest 47 passed; OpenAPI matched. US-13-03 stays open.
    - [x] **E13-10** — Build unit and property-based tests for nested logic, boundary values, nulls and malformed expressions. Evidence: `expressions/test_condition_properties.py` covers nested `and`/`or`/`not`, missing/null/empty values, integer bounds `1` and `10000`, currency `0.0` vs `0.00`, date equality bounds and malformed documents. Hypothesis 6.179.0 (`derandomize=True`, 40 examples) checks generated nested expressions parse and evaluate, double negation matches the original, null/missing comparisons stay false, and junk documents raise `ValidationError`. `condition-ast.property.test.ts` uses seeded generator `20261230` for 40 nested expressions, double negation, malformed rejection and null comparison false. Verified: `check.sh` exit 0, Pytest 373 passed including `expressions/test_condition_properties.py`; Vitest 48 passed including `condition-ast.property.test.ts`; OpenAPI matched.

## E14 — Metadata-driven form runtime and assisted designer

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E08, E09, E10, E13 · **Source:** §8, §19.

**Acceptance / definition of done:** Published create/edit/view forms render without entity-specific code and enforce server-backed validation/permissions.

- [x] **US-14-01 — Render configurable form layouts**

    **Type:** User story · **Priority:** P0 · **Parent:** `E14` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to define forms from stable fields and reusable components, so that new forms can render without entity-specific UI code.

    **Acceptance criteria (all applicable must be verified):**

    - Form version is separate from entity schema.
    - supported fields, layouts and backend error mapping render correctly on desktop/mobile.

    **Implementation tasks:**

    - [x] **E14-01** — Define form version schema separate from entity definition, referencing stable field IDs and layout nodes. Evidence: `forms_form` stores a draft format-version-1 definition and `forms_formversion` stores an immutable snapshot with FORCE RLS and composite same-tenant FKs. Layout nodes are `section`, `group`, `columns` and `field` and reference stable field UUIDs. Field type, required and validation stay on the entity. `forms.layout.parse_form_definition` rejects unknown keys, duplicate node IDs, duplicate field placement, archived or unknown field IDs, depth above 8 and more than 200 nodes. Changing a field label does not rewrite a published form snapshot, and a later draft layout edit does not rewrite that snapshot. `GET .../fields/{fieldId}/dependencies` now reports form IDs and aliases; archive of a field placed on a form returns 409 `DEPENDENCY_EXISTS`. `contracts/form-definition.v1.json` matches Python and TypeScript fixtures. Form HTTP APIs and runtime rendering remain later E14 work. Verified: `check.sh` exit 0, Pytest 454 passed including `forms/test_form_definition.py` and `forms/tests.py`; Vitest 60 passed including `form-definition.test.ts`; OpenAPI matched. US-14-01 stays open.
    - [x] **E14-02** — Build reusable field component registry/adapters; implement every supported pilot field type with loading/error/disabled states. Evidence: `apps/web/src/components/forms/field-registry.tsx` maps every `EntityField.FieldType` including text, numeric, date/time/datetime, choice, boolean, user, lookup, attachment and system types. Controls expose loading status, field errors, disabled and read-only states; system fields stay locked; attachment upload stays disabled until E17. Unknown types render an alert. Studio synthetic and live preview render these adapters without writing live records. Verified: `check.sh` exit 0, Pytest 454 passed; Vitest 66 passed including `field-registry.test.tsx`; OpenAPI matched. Browser: Studio preview showed labeled disabled text/currency/date/boolean/datetime controls; live preview was denied without `record.read`; Validate draft succeeded by click and keyboard; 390×844 preview remained usable; entity editor still listed the same fields. US-14-01 stays open.
    - [x] **E14-03** — Integrate React Hook Form and Zod for UX validation; map backend error codes to individual fields and form errors. Evidence: `RecordForm` uses React Hook Form and Zod for required/format UX checks. `mapRecordFormErrors` maps visible `fieldId` errors onto controls, omits hidden IDs from named messages, and maps `UNIQUE_CONFLICT`, `RECORD_VERSION_CONFLICT` and `SCHEMA_VERSION_CONFLICT` to form alerts. Studio synthetic form check validates sample values without creating or changing live records. Backend validation remains authoritative. Verified: `check.sh` exit 0, Pytest 454 passed; Vitest 73 passed including `record-form.test.tsx`, `record-form-schema.test.ts` and `record-form-errors.test.ts`; OpenAPI matched. Browser: invalid Amount `ten` showed `Enter a decimal value.`; corrected values succeeded by click and keyboard; 390×844 layout remained usable; live preview stayed denied without `record.read`. US-14-01 stays open.
    - [x] **E14-04** — Implement responsive columns, groups, sections, field insertion and ordering using basic controls. Evidence: builders with `application.configure` can `GET/POST .../entities/{entityId}/forms` and `GET/PATCH .../forms/{formId}`. Create stores an empty format-version-1 layout. PATCH saves section, group, columns and field nodes that reference stable field IDs. Duplicate aliases return 409 `UNIQUE_CONFLICT`; stale form revisions return 409 `DRAFT_REVISION_CONFLICT`. The entity editor designer inserts, reorders and removes those nodes with basic controls and stacks columns on narrow screens. Verified: `check.sh` exit 0, Pytest 456 passed including `forms/test_form_api.py`; Vitest 76 passed including `form-designer.test.tsx` and `form-layout.test.tsx`; OpenAPI matched. Browser: created Request form, added a section, 2-column row and group, inserted Request title, Amount and Status, reordered Request title above Amount, saved (`PATCH` 200) and reloaded the same layout. At 390×844 the two-column preview stacked; at 802px it used two columns. Studio synthetic preview and the organizations list still loaded.

- [ ] **US-14-02 — Render authorized forms with rules and attachments**

    **Type:** User story · **Priority:** P0 · **Parent:** `E14` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a business user, I want to create, edit and view records using permitted fields and workflow actions, so that I can complete tasks without encountering unauthorized controls.

    **Acceptance criteria (all applicable must be verified):**

    - Defaults, conditions, lookups and attachments follow permissions.
    - workflow editability is server-authoritative and preview cannot upload live data inadvertently.

    **Implementation tasks:**

    - [x] **E14-05** — Implement create/edit/view modes, server-provided defaults and permission-aware field visibility/read-only rendering. Evidence: draft runtime `GET .../forms/{formId}/runtime?mode=` requires `application.configure` and does not read live records. Published runtime `GET .../entities/{entityId}/forms/{formId}/runtime?mode=&recordId=` requires `record.create` for create, `record.update` and `record.read` for edit, and `record.read` for view. Create values come from snapshot or live defaults and `defaultWhen`. Hidden, unreadable, labels and defaults are omitted; view, system, attachment and `readOnly` fields stay locked. Publish freezes active forms into `forms_formversion` and writes `formVersions` into the application manifest; rollback restores those pointers. Studio mode preview uses the saved draft layout, does not write live records, and supports create, edit and view. Verified: `check.sh` exit 0, Pytest 458 passed including `forms/test_form_runtime.py`; Vitest 78 passed including `form-runtime.test.tsx` and `form-designer.test.tsx`; OpenAPI matched. Browser: create-mode preview applied the server default `Studio default title`; edit-mode preview stayed editable and Check mode preview succeeded by click and keyboard with `Mode preview is valid. Live records were not changed.`; view mode locked Request title, Amount and Status and hid submit; at 390×844 view mode still locked and the two-column preview stacked. Studio application page and the organizations list still loaded. US-14-02 stays open.
    - [x] **E14-06** — Implement conditional show/hide, required/read-only and cross-field rules with cycle detection and predictable evaluation order. Evidence: form runtime returns readable `visibleWhen`, `requiredWhen`, `readOnlyWhen` and `constraint` rules and omits `defaultWhen`. Evaluation order is permission mask, then visibility, then required, read-only and cross-field constraints. Rules that reference unreadable fields are omitted; unreadable `visibleWhen` dependencies hide the field and unreadable `readOnlyWhen` dependencies lock it, without naming the hidden field. Hidden fields stay out of layout and submit; stored hidden values are retained. Visibility and default cycles are rejected at save and again at runtime. The TypeScript mode preview uses the shared condition evaluator; the backend remains authoritative. Verified: `check.sh` exit 0, Pytest 460 passed including `forms/test_form_runtime.py`; Vitest 82 passed including `form-field-rules.test.ts` and `form-runtime.test.tsx`; OpenAPI matched. Browser: Amount stayed hidden until Request title was `Show amount`, then appeared required; empty Amount showed `This field is required.`; filling Amount succeeded by click; changing the title hid Amount again and keyboard submit succeeded; view mode locked fields and kept Amount hidden; at 390×844 the shown Amount field stacked under Request title. Temporary Amount rules were removed afterwards. Studio application page and the organizations list still loaded. US-14-02 stays open.
    - [x] **E14-07** — Implement lookup selectors using authorized paginated query endpoints; handle stale/removed options gracefully. Evidence: lookup selectors search authorized `GET .../entities/{entityId}/lookups` and `GET .../lookups/users` with signed `cursor`/`nextCursor`. Values stay UUID strings. Missing, deleted or unauthorized targets keep the stored UUID and render `Unavailable lookup` without disclosing the missing label. Draft mode preview stays isolated and does not fetch live lookups. Runtime lookup fields project `configuration.targetEntityId`; published runtime `lookups` resolve authorized labels. Verified: `check.sh` exit 0, Pytest 463 passed including `forms/test_form_runtime.py`, `records/test_query_lookups.py` and `records/test_query_api.py`; Vitest 85 passed including `lookup-selector.test.tsx` and `record-form-schema.test.ts`; OpenAPI matched. Browser: a temporary Approver user field on the saved Request form rendered a disabled search control with `Lookup search is unavailable in draft preview.`; no `/lookups` requests were made; Check mode preview succeeded by click and keyboard; view mode locked Approver and hid submit; at 390×844 Approver stacked under the group. Temporary Approver layout and field were restored afterwards. Studio Requests page and the organizations list still loaded. US-14-02 stays open.
    - [ ] **E14-08** — Integrate file upload components after E17; prevent draft previews from uploading live data inadvertently.
    - [ ] **E14-09** — Implement workflow-state-specific editability and action availability from backend policy; do not trust disabled UI for security.

- [x] **US-14-03 — Design, preview and submit multiple forms**

    **Type:** User story · **Priority:** P0 · **Parent:** `E14` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to configure action-specific forms and test them safely, so that users receive the right form and recover from conflicts.

    **Acceptance criteria (all applicable must be verified):**

    - Form selection and synthetic preview work.
    - stale/duplicate submissions and unsaved changes are handled.
    - usability and raw-API bypass tests pass.

    **Implementation tasks:**

    - [x] **E14-10** — Implement multiple forms per entity and configured form selection per action/view. Evidence: an entity can store multiple format-version-1 forms. Draft `GET/PATCH .../entities/{entityId}/form-selection` stores create/edit/view form IDs and later view bindings. The first form create binds empty actions to that form. Publish freezes `formSelections` into the application manifest; later draft selection edits do not rewrite the published snapshot. Selected draft and published runtime resolve the configured action form, or a view binding when `viewId` is supplied. View bindings persist in draft and publish/validate rejects them with `FORM_VIEW_MISSING` until views exist. If active forms exist and all actions are unbound, validate fails `FORM_SELECTION_REQUIRED`. Draft selection GET/PATCH require `application.configure`. Published selection GET requires `record.read`. Foreign-org 404 and anonymous 401 are enforced. Verified: `check.sh` exit 0, Pytest 468 passed including `forms/test_form_api.py`, `forms/test_form_runtime.py` and `forms/test_form_selection.py`; Vitest 86 passed including `form-selection.test.ts` and `form-designer.test.tsx`; OpenAPI matched. Browser: saved Request form for create/edit/view; created Approval form; bound create to Request form and edit/view to Approval form; edit/view preview used the empty Approval form and create preview restored Request form fields; Check mode preview succeeded by click; 390×844 selection controls stacked and remained usable. Selection was restored to Request form for all actions afterwards. US-14-03 stays open.
    - [x] **E14-11** — Build basic property editor and synthetic-data preview; keep drag-and-drop, undo/redo and advanced layout for V1. Evidence: the Studio form designer has a Properties panel for draft form name, create/edit/view modes, section and group labels, column count and field span. Field type, required, read-only and rule kinds stay read-only on the stored field. PATCH of a form definition can rename the form; the stored name follows the definition and the alias stays unchanged. The synthetic preview uses the shared `contracts/form-synthetic-samples.v1.json` samples, including unsaved layout edits, isolated lookups and no live record writes. Drag-and-drop, undo/redo and advanced layout remain V1. Verified: `check.sh` exit 0, Pytest 469 passed including `applications/test_preview_samples.py` and `forms/test_form_api.py`; Vitest 87 passed including `form-synthetic-samples.test.ts` and `form-designer.test.tsx`; OpenAPI matched. Browser: selected Section and Request title, edited the section label and span, saw unsaved edits in the synthetic preview while mode preview kept the saved layout, Check synthetic preview succeeded by click, save persisted after reload, and 390×844 properties plus synthetic samples stacked and remained usable. Temporary label and span edits were restored afterwards. US-14-03 stays open.
    - [x] **E14-12** — Handle unsaved changes, stale record version conflicts and submission retries; prevent accidental double submission. Evidence: the Studio form designer warns before discarding unsaved layout or selection edits, keeps a dirty layout when mode preview stays on the same bound form, and blocks reload/leave while unsaved. Runtime forms lock submit while a request is in flight, reuse the same create `Idempotency-Key` on an identical retry, map `RECORD_VERSION_CONFLICT` / `SCHEMA_VERSION_CONFLICT`, and block another save until reload. Designer save maps `DRAFT_REVISION_CONFLICT`. Verified: `check.sh` exit 0, Pytest 469 passed; Vitest 95 passed including `form-designer.test.tsx`, `form-runtime.test.tsx`, `record-form.test.tsx`, `record-api.test.ts` and `record-submit.test.ts`; OpenAPI matched. Browser: unsaved layout and selection banners appeared, cancelling a form switch kept the extra section, confirming discarded it, mode preview did not reset the dirty layout, synthetic preview submit succeeded, reload kept the saved Request form layout, and 390×844 still showed the unsaved banner. Selection was restored to Request form. Generic published record pages remain E15. US-14-03 stays open.
    - [x] **E14-13** — Test rendering, invalid metadata, keyboard navigation, responsive layout, error display and raw API bypass attempts. Evidence: runtime and designer tests cover field rendering, required and backend error display, keyboard submit/save, two-column stacking (`grid-cols-1` and `md:grid-cols-2`), and invalid layout/selection documents. API tests reject unknown node kinds, unsupported format versions, invalid runtime modes, missing CSRF, employee draft writes, and raw hidden/read-only record writes after published runtime omitted or locked those fields. Hidden-field errors omit the field ID and label. Verified: `check.sh` exit 0, Pytest 469 passed including `forms/test_form_api.py` and `forms/test_form_runtime.py`; Vitest 99 passed including `form-runtime.test.tsx`, `form-designer.test.tsx`, `form-layout.test.tsx` and `form-definition.test.ts`; OpenAPI matched. Browser: Request form rendered title, amount and status; invalid Amount `not-money` showed `Enter a decimal value.`; synthetic preview submitted from the focused button with Enter; mode preview succeeded; 390×844 stacked Request title above Amount; raw PATCH without CSRF returned 403, invalid layout and `mode=delete` returned 400, and the saved layout stayed a section. Temporary Amount and viewport changes were restored afterwards. Generic published record pages remain E15.

## E15 — View builder, application runtime and data grids

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E08, E12, E14 · **Source:** §9, §19.

**Acceptance / definition of done:** Authorized users can navigate published apps and complete CRUD using configurable views with no hardcoded entity screens.

- [x] **US-15-01 — Navigate generated applications and records**

    **Type:** User story · **Priority:** P0 · **Parent:** `E15` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a business user, I want to open published applications, lists and record details, so that I can operate a new app without custom pages.

    **Acceptance criteria (all applicable must be verified):**

    - Runtime navigation comes only from published metadata.
    - CRUD screens handle empty, forbidden, loading and error states.

    **Implementation tasks:**

    - [x] **E15-01** — Define view metadata schema for entity, columns, labels, sort, filters, available actions and form references. Evidence: `views_view` stores a draft format-version-1 definition and `views_viewversion` stores an immutable snapshot with FORCE RLS and composite same-tenant FKs. A view definition stores `viewId`, `entityId`, `name`, `kind` `grid`, columns with field IDs and labels, sort, query-language filters, actions `create`/`edit`/`view`/`delete` and form references. Field type and validation stay on the entity. `views.definition.parse_view_definition` rejects unknown keys, unsupported kinds or actions, duplicate columns, more than 40 columns, more than 3 sort fields and invalid filters. Unknown, archived or type-mismatched field IDs are rejected. Changing a field label does not rewrite a published view snapshot. Form view bindings and navigation `targetViewId` values must reference an active view. Publish freezes active views into the application manifest; compatible rollback restores those pointers. `GET .../fields/{fieldId}/dependencies` reports view IDs and aliases. `contracts/view-definition.v1.json` matches Python and TypeScript fixtures. View HTTP APIs and runtime grids remain later E15 work. Verified: `check.sh` exit 0, Pytest 575 passed including `views/test_view_definition.py`; Vitest 109 passed including `view-definition.test.ts`; OpenAPI matched. US-15-01 stays open.
    - [x] **E15-02** — Implement runtime application launcher and navigation from published configuration only. Evidence: members can `GET /organizations/{organizationId}/runtime/applications` and `GET .../applications/{applicationId}/runtime`. Lists include only `published` applications with an active version. Detail returns frozen `name`, `description`, `icon` and published navigation from the snapshot. Later draft renames or navigation edits do not change that runtime. Unpublished, draft, archived, missing or foreign applications return 404. Anonymous 401. Studio list still requires `application.configure`. These routes grant no record access. Members open published applications at `/organizations/{organizationId}/apps`. Verified: isolated `check.sh` exit 0, Pytest 578 passed including `applications/test_runtime_api.py`; Vitest 114 passed including `application-launcher.test.tsx` and `application-runtime.test.tsx`; OpenAPI matched. Browser: signed-in member opened Runtime Browser Org, saw published Requests only from the snapshot, used Open requests navigation, and a missing application showed `This application is not available.`
    - [x] **E15-03** — Implement generic record grid, details page and create/edit routes; include loading, empty, forbidden and error states. Evidence: published view runtime `GET .../applications/{applicationId}/views/{viewId}/runtime` requires membership and `record.read`, returns the frozen snapshot, omits unreadable columns, and returns 403 without naming a field when sort or filter references an unreadable field. Record-only schema GET omits unreadable fields. Generic routes render published navigation, grids, details and create/edit without hardcoded entity screens. Screens show `Loading records…` / `Loading form…`, `No records are available.`, `You cannot view these records.`, missing targets, and query errors. View routes use a configured view form when present, otherwise the selected action form. Selected form runtime falls back to the action form when `viewId` has no view binding. Verified: isolated `check.sh` exit 0, Pytest 578 passed including `views/test_runtime_api.py` and `forms/test_form_selection.py`; Vitest 114 passed including `record-grid.test.tsx`, `record-screens.test.tsx` and `application-runtime.test.tsx`; OpenAPI matched. Browser: owner/builder without record grants saw `You cannot view these records.`; after employee assignment the empty list showed `No records are available.`; create stored `Printer paper`, detail locked Title, edit saved `Printer paper reams`, the grid listed that row, 390×844 had no horizontal overflow, and a guessed application showed `This application is not available.`

- [x] **US-15-02 — Customize grids and saved views**

    **Type:** User story · **Priority:** P0 · **Parent:** `E15` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a business user, I want to filter, sort, select and save relevant record views, so that I can work efficiently with large authorized datasets.

    **Acceptance criteria (all applicable must be verified):**

    - Server-driven query controls and type-aware columns work.
    - row/bulk actions enforce per-record access and saved views handle stale fields.

    **Implementation tasks:**

    - [x] **E15-04** — Implement server-side pagination, sorting, filtering, search and reset with URL/state behavior defined. Evidence: runtime lists send `search`, equality `filter`, `sort`, `pageSize` and signed `cursor` to `POST .../records/query`. URL state uses `q`, `sort`, `direction`, `filterField`, `filterValue`, `cursor` and `pageSize`. Published view filter/sort remain defaults until the URL overrides them. Reset clears the URL. Next writes `nextCursor`; Previous clears `cursor`. Invalid extra filters stay client-side and keep the view filter. Verified: `check.sh` exit 0, Pytest 579 passed; Vitest 126 passed including `record-list-query.test.ts`, `record-screens.test.tsx` and `record-grid.test.tsx`; OpenAPI matched. Browser: 27 synthetic records, page size 25 showed Next/Previous, search `Printer` and `Query item 26` narrowed to one row, equality filter `Query item 01` returned that row, Title sort ordered `Printer paper reams` then `Query item 01`, unmatched search showed `No records match this query.`, Reset restored 27 rows, record detail still opened, and 390×844 had no horizontal overflow. US-15-02 stays open.
    - [x] **E15-05** — Implement configurable columns and visibility, type-aware formatting and authorized lookup labels. Evidence: runtime grids request `relationshipDepth` 1 and format cells from published field types, options and currency. Column visibility uses URL `columns`; at least one readable column stays visible. Query depth 0 still omits `lookups`. Depth 1 returns authorized labels and `missing: true` with `label: null` for unauthorized or missing targets. Hidden lookup fields stay omitted. Verified: `check.sh` exit 0, Pytest 581 passed; Vitest 129 passed including `record-grid.test.tsx`, `record-list-query.test.ts` and `record-screens.test.tsx`; OpenAPI matched. Browser: Printer row showed `True`, `12.50 INR` and `Acme Paper`; hiding Amount wrote `columns` and removed that header; last remaining column could not be hidden; search/Reset still worked; record detail and create still opened; 390×844 had no horizontal overflow. US-15-02 stays open.
    - [x] **E15-06** — Implement permitted row actions and selections; define and cap bulk operations with per-record authorization and result reporting. Evidence: published view runtime intersects configured actions with current grants. Runtime lists show permitted create, edit, view and delete controls. Selection and bulk delete appear only when delete is granted. `POST .../records/bulk-delete` caps at 50 records, reauthorizes each record, and returns HTTP 200 with per-record results. Default employee roles still have no `record.delete` grant. Verified: `check.sh` exit 0, Pytest 583 passed including `records/test_bulk_delete.py` and `views/test_runtime_api.py`; Vitest 131 passed including `record-grid.test.tsx` and `record-screens.test.tsx`; OpenAPI matched. Browser: published view showed Open/Edit/Delete and selection; selecting two records and Delete selected reported `Deleted 2 records. 0 could not be deleted.` and the list dropped from 27 to 25; row Delete dropped the list to 24; Printer paper reams remained; record detail, edit and create still opened; 390×844 had no horizontal overflow. US-15-02 stays open.
    - [x] **E15-07** — Implement saved filtered views and ownership/access policy; validate stale field references after schema change. Evidence: owner-scoped saved filters persist format-version-1 queries. `GET/POST /organizations/{organizationId}/entities/{entityId}/saved-filters` and `GET/DELETE /organizations/{organizationId}/saved-filters/{filterId}` require membership and current `record.read`. Create, list, load and delete are owner-only; a peer sees an empty list and 404. Owner administration does not grant saved-filter access. Load revalidates the current schema and rejects archived or unreadable fields as incompatible without naming IDs. Execute goes through `query_entity_records`. DELETE does not revalidate schema so a stale filter can still be deleted. Runtime URL `savedFilter` loads the saved query with `relationshipDepth` 1. Saving writes a savedFilter-only URL and drops leftover ad-hoc filter parameters. Published views drop archived columns and reject archived sort or filter fields with 400 `View is incompatible with the current schema.` without naming IDs. Views cannot grant access. Verified: isolated `check.sh` exit 0, Pytest 585 passed including `records/test_saved_filter_api.py` and `views/test_runtime_api.py`; Vitest 129 passed in 59 files including `record-list-query.test.ts`, `record-screens.test.tsx` and `application-runtime.test.tsx`; OpenAPI matched. Browser: the list showed Saved filter and Save filter; Title=`Printer paper reams` filtered to 1 record; Save created `Printer only`; Reset restored 24; applying `Printer only` wrote `savedFilter` and returned 1 record; Delete restored 24. After an owner-DB archive of Title, saved filter `Stale title` showed `Saved filter is incompatible with the current schema.` and the Title column was dropped; stale delete still succeeded and restored 24 records with Needed/Amount/Vendor headers. Title was restored; create still opened; 390×844 had no horizontal overflow.

- [x] **US-15-03 — Configure views and export authorized data**

    **Type:** User story · **Priority:** P0 · **Parent:** `E15` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to preview views and enable safe record exports, so that users see only permitted data across screens and files.

    **Acceptance criteria (all applicable must be verified):**

    - View editor uses safe draft context and export uses server permissions.
    - grid navigation, bulk failure, mobile and hidden-field tests pass.

    **Story evidence:** Draft view configuration and synthetic preview stay isolated from live records. Export actions follow current `record.export` grants and the export API remains the authority. Runtime navigation, no-access, hidden-field, pagination, bulk-failure, mobile and keyboard tests passed. Isolated `infrastructure/scripts/check.sh` after parking unfinished E14-08: exit 0, Pytest 590 passed, Vitest 142 passed in 60 files, OpenAPI matched.

    **Implementation tasks:**

    - [x] **E15-08** — Integrate permission-aware export actions from E18; keep server as final authority. Evidence: frozen view actions still omit export. Runtime view appends `export` and schema `canExport` is true only when the actor currently has both `record.read` and `record.export`. Runtime lists show Export selected, Export matching records and Export all permitted records from those server flags. Selection appears when delete or export is granted. Download uses the existing export API and `Accept: */*`. Seeded roles still have no default `record.export` grant. Verified: `check.sh` exit 0, Pytest 587 passed including `views/test_runtime_api.py` and `records/test_export_records.py`; Vitest 136 passed in 60 files including `record-screens.test.tsx`; OpenAPI matched. Browser: after an explicit local employee `record.export` own grant, the 24-record list showed the export actions; matching export reported `Exported 24 records.`; Title=`Printer paper reams` matching export and selected export each reported `Exported 1 record.`; Reset restored 24 records; create and record detail still opened; 390×844 had no horizontal overflow. After temporarily removing that grant, the export actions disappeared while delete selection remained; the grant was restored. US-15-03 stays open.
    - [x] **E15-09** — Build assisted view configuration editor and preview against published/draft-safe context. Evidence: builders with `application.configure` can `GET/POST .../entities/{entityId}/views`, `GET/PATCH .../views/{viewId}` and `GET .../views/{viewId}/preview`. Create stores a format-version-1 grid with the first active field. PATCH uses the view `draftRevision`. Preview returns the saved draft, column metadata, two synthetic rows, empty lookups and `liveRecords: false`. Later draft edits do not change published runtime. Owner/employee 403; foreign 404; anonymous 401; missing CSRF 403. Invalid or archived fields return 400 without naming IDs. Studio ViewDesigner on the entity editor creates, selects and saves columns, labels, sort, filter, actions and form bindings, and shows a synthetic preview with no live Open links. Views grant no record access. Verified: `check.sh` exit 0, Pytest 590 passed including `views/test_view_api.py`; Vitest 137 passed in 61 files including `view-designer.test.tsx` and `entity-editor.test.tsx`; OpenAPI matched. Browser: the seed entity editor loaded the published Open requests draft with Title/Needed/Amount/Vendor columns and a synthetic preview of `Sample text`, `False`, `1.00 INR`, `—` and zero Open links. Saving Title as `Request title` reported `View saved.` and the draft preview header became `Request title`, while the published runtime list still showed Title and 24 authorized records. The Title label was restored and saved. 390×844 had no horizontal overflow and stacked the designer. US-15-03 stays open.
    - [x] **E15-10** — Test runtime navigation, no-access states, hidden field leaks, stable pagination, bulk failures, mobile overflow and keyboard usability. Evidence: runtime tests cover published navigation, unpublished applications, unpublished navigation targets, no-access denials, hidden published columns and leaked hidden values, stable HTTP paging without skip or repeat, partial bulk-delete reports, grid overflow wrapping, keyboard sort/select/apply/next and keyboard view save. Query HTTP pages omit hidden field IDs and values; unknown select IDs return 400 without record titles. Verified: `check.sh` exit 0, Pytest 591 passed including `records/test_query_api.py`, `records/test_bulk_delete.py` and `views/test_runtime_api.py`; Vitest 146 passed in 61 files including `record-screens.test.tsx`, `record-grid.test.tsx`, `application-runtime.test.tsx` and `view-designer.test.tsx`; OpenAPI matched. Browser: published Open requests navigation opened the 24-record list; an unpublished view ID showed `This navigation target is not in the published application.`; Title sort from the focused header with Enter ordered `Printer paper reams` first; search `Printer paper reams` returned 1 record; `columns` kept only the Title header; Reset restored 24; 390×844 had no horizontal overflow. Live API: pageSize 1 returned distinct record IDs; unknown select returned 400 `VALIDATION_FAILED` without titles; stale bulk delete returned 200 with two `RECORD_VERSION_CONFLICT` failures and left 24 records.

- [ ] **GATE-D** — Review all applicable acceptance criteria, attach evidence, document unresolved blockers and approve this stage before dependent production rollout.

---

# Stage E — Workflow, files, portability and durable jobs

**Indicative timing:** Weeks 20–33 (illustrative). **Exit:** End-to-end approval lifecycle works, supporting services are permission-safe and failures recoverable.

## E16 — Workflow definitions, approval engine and task inbox

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E07, E08, E10, E13, E15 · **Source:** §11, §17, §19, vertical slice.

**Acceptance / definition of done:** Purchase requests follow metadata-defined state/approval transitions atomically and idempotently; active instances remain version-pinned.

- [ ] **US-16-01 — Define and validate workflow lifecycles**

    **Type:** User story · **Priority:** P0 · **Parent:** `E16` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to configure states, transitions and approval policies, so that invalid or contradictory process definitions cannot be published.

    **Acceptance criteria (all applicable must be verified):**

    - Versioned state graph rejects unreachable/invalid references.
    - separation of duties, terminal states and editing/comment policies are explicit.

    **Implementation tasks:**

    - [ ] **E16-01** — Define workflow definitions, immutable versions, states, transitions, guards, assignments and terminal state semantics.
    - [ ] **E16-02** — Define initial state, allowed submit/approve/reject/request-changes/resubmit/cancel behavior and editable fields per state.
    - [ ] **E16-03** — Implement workflow validation: unique states/transitions, valid references, reachability, terminal paths and intentional loops.
    - [ ] **E16-04** — Define separation of duties, self-approval policy, required comments and approved-record edit/reapproval policy.

- [ ] **US-16-02 — Execute conditional approval workflows**

    **Type:** User story · **Priority:** P0 · **Parent:** `E16` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a requester, I want to submit a record and route it to the correct approver, so that requests follow the configured business rules.

    **Acceptance criteria (all applicable must be verified):**

    - Instances pin versions.
    - assignment is membership-aware.
    - sequential approval and threshold boundary route correctly.
    - ambiguous guards have defined outcomes.

    **Implementation tasks:**

    - [ ] **E16-05** — Create workflow_instances, tasks and events with tenant/record references and pinned workflow/rule versions.
    - [ ] **E16-06** — Implement canonical transition service shared by record transition and task completion APIs.
    - [ ] **E16-07** — Resolve user/role approvers against current tenant membership, permissions and configured assignment rules; prevent self-approval unless explicitly allowed.
    - [ ] **E16-08** — Implement sequential approval and configurable amount threshold (> ₹50,000 routes to finance; exactly ₹50,000 does not).
    - [ ] **E16-09** — Implement conditional transitions with deterministic precedence and explicit behavior when none/multiple guards match.

- [ ] **US-16-03 — Make workflow transitions atomic and replay-safe**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E16` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a developer, I want to commit state, task, audit and outbox changes together, so that concurrent or repeated approvals never duplicate effects.

    **Acceptance criteria (all applicable must be verified):**

    - Simultaneous transitions allow one valid outcome.
    - repeated request or stale task produces deterministic result without extra audit/outbox effects.

    **Implementation tasks:**

    - [ ] **E16-10** — Use database transactions and row/optimistic locks for atomic record state, task completion, audit and outbox creation.
    - [ ] **E16-11** — Implement idempotency/replay-safe transition requests and stale-task conflict handling; ensure double click creates no duplicate event.

- [ ] **US-16-04 — Complete tasks and handle workflow exceptions**

    **Type:** User story · **Priority:** P0 · **Parent:** `E16` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an approver, I want to act from my task inbox, request changes or reassign exceptions, so that requests can progress or recover from missing approvers.

    **Acceptance criteria (all applicable must be verified):**

    - Authorized actions/comments/history work.
    - withdraw/resubmit manages pending tasks.
    - missing/deactivated approvers route to audited reassignment.

    **Implementation tasks:**

    - [ ] **E16-12** — Implement task inbox, my pending tasks, approval form/actions, comments and record status/history view.
    - [ ] **E16-13** — Implement rejection, request changes, resubmission and withdrawal; cancel or recreate pending tasks according to explicit lifecycle policy.
    - [ ] **E16-14** — Implement missing/deactivated approver exception queue with authorized manual reassignment and audit.

- [ ] **US-16-05 — Control overrides, reapproval and workflow configuration**

    **Type:** User story · **Priority:** P0 · **Parent:** `E16` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an organization administrator, I want to configure and administer workflows with explicit exception controls, so that manual intervention remains accountable.

    **Acceptance criteria (all applicable must be verified):**

    - Override requires reason and authorization.
    - approved edits honor reapproval policy.
    - assisted editor and branch/concurrency/version tests pass.

    **Implementation tasks:**

    - [ ] **E16-15** — Implement controlled administrative override requiring authorization, reason and audit; expose no silent bypass.
    - [ ] **E16-16** — Implement approved-record modification checks and reapproval when configured; test rule/data changes during active process.
    - [ ] **E16-17** — Build assisted state/transition configuration UI (lists/forms); defer visual graph editor.
    - [ ] **E16-18** — Run workflow unit, integration, concurrency and end-to-end tests including all branches, invalid transitions and version pinning.

## E17 — Files and attachment lifecycle

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E06, E07, E10 · **Source:** §7, §13, §17.

**Acceptance / definition of done:** Private tenant-scoped files are accessible only to authorized users; unsafe or oversize uploads are rejected.

- [x] **US-17-01 — Upload and quarantine private files**

    **Type:** User story · **Priority:** P0 · **Parent:** `E17` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a business user, I want to attach supported documents securely, so that unsafe or foreign-tenant files never become usable attachments.

    **Acceptance criteria (all applicable must be verified):**

    - Private storage and validated keys/quotas are enforced.
    - finalize verifies object metadata and quarantine prevents release on scan failure.

    **Implementation tasks:**

    - [x] **E17-01** — Create file and record_attachment metadata with tenant, uploader, classification, size, checksum, status and retention fields. Evidence: `files.StoredFile` and `files.RecordAttachment` store tenant, uploader, object key, filename, content type, classification, size, checksum, status, scan status and `retain_until`. Ready files require a clean scan. Attachments require a same-tenant ready file and attachment field. Composite FKs and FORCE RLS hide foreign-tenant rows. Upload HTTP, storage and scanning remain later E17 work. Verified: `check.sh` exit 0, Pytest 483 passed including `files/tests.py` and `tenancy/test_rls.py`; Vitest 99 passed; OpenAPI matched.
    - [x] **E17-02** — Configure private S3-compatible storage and separate environments; prohibit public bucket access. Evidence: local/CI Compose runs SeaweedFS 4.56 with S3 on `127.0.0.1:8333`. Local bucket `businessos-local` and CI bucket `businessos-ci` are created by `ensure_private_bucket`; anonymous GET of a stored object returns 403. Staging and production reject missing storage settings, local bucket names, placeholder credentials and the emulator endpoint. Production provider, region and credentials remain founder decisions. Verified: `check.sh` exit 0, Pytest 488 passed including `files/test_object_storage.py`; Vitest 99 passed; OpenAPI matched. Anonymous curl of `businessos-ci/health/private-probe.txt` returned 403.
    - [x] **E17-03** — Implement authorized upload initiation, file size/count quotas, extension/MIME/content validation and safe generated object keys. Evidence: `POST /organizations/{organizationId}/files/uploads` requires `record.create`, CSRF and a write-capable organization. Declared `.pdf`/`.png`/`.jpg`/`.jpeg` types, matching MIME and size `1..MAX_UPLOAD_BYTES` are required. The server generates `org/{organizationId}/files/{fileId}` and ignores client object keys. Oversize, disallowed type, MIME mismatch and path filenames return 400 and create no file row. Organization and pending-upload quotas return 409 `QUOTA_EXCEEDED`. Success returns a pending file and a short-lived PUT URL. Byte content is verified at finalize. Owner/auditor 403; foreign organization 404. Verified: `check.sh` exit 0, Pytest 497 passed including `files/test_upload_api.py`; Vitest 99 passed; OpenAPI matched.
    - [x] **E17-04** — Implement upload finalization with object existence/size verification; prevent attachment of another tenant's objects. Evidence: `POST /organizations/{organizationId}/files/{fileId}/finalize` requires `record.create`, CSRF, the original uploader and a write-capable organization. Finalize loads only the tenant-scoped file row and generated object key. Missing objects return 400 and leave the file pending. Size mismatch or non PDF/PNG/JPEG bytes reject the file. Success stores SHA-256, verified size and `status=uploaded`. Client object keys are rejected. Foreign or guessed file IDs return 404. Attachment HTTP remains E17-06; ready-file attachment already requires a same-tenant ready file. Verified: `check.sh` exit 0, Pytest 503 passed including `files/test_finalize_api.py`; Vitest 99 passed; OpenAPI matched.
    - [x] **E17-05** — Implement quarantine and malware scanning before release to other users; define scanning failure policy. Evidence: finalize quarantines the uploaded file and scans stored bytes before release. Local/CI `MALWARE_SCANNER=signature` marks clean files `ready` and EICAR fixtures `rejected`/`infected`. Scanner failure or a missing dedicated remote scanner leaves `status=quarantined` and `scanStatus=failed`; failed scans never become ready. Staging and production must not use the local signature scanner. Production scanner vendor remains a founder decision. Verified: `check.sh` exit 0, Pytest 507 passed including `files/test_scan.py`; Vitest 99 passed; OpenAPI matched.

- [x] **US-17-02 — Access and manage attachments safely**

    **Type:** User story · **Priority:** P0 · **Parent:** `E17` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a business user, I want to link, download and remove authorized attachments, so that files remain private throughout their lifecycle.

    **Acceptance criteria (all applicable must be verified):**

    - Link/download authorization and safe disposition work.
    - signed URLs expire, cleanup reconciles quota, and forged/oversized/malicious upload tests pass.

    **Implementation tasks:**

    - [x] **E17-06** — Implement attachment linking/unlinking with entity/record/field permissions and audit; handle records deleted during upload. Evidence: `GET/POST /organizations/{organizationId}/records/{recordId}/attachments` and `DELETE .../attachments/{attachmentId}` list, link and unlink ready files. Link/unlink require `record.update`, CSRF, field write, the original uploader, a same-tenant ready/clean file, field type/size/count limits, and `expectedRecordVersion` or `If-Match`. Success bumps `recordVersion` and audits `record.attachment.link`/`unlink`. Unlink leaves the file row. Soft-deleted records, including records deleted during upload, return 404; finalize can still complete independently. Foreign or guessed IDs return 404. Owner 403; auditor can list and cannot link; missing CSRF 403; hidden field IDs are omitted from errors. Responses omit download URLs. Verified: `check.sh` exit 0, Pytest 517 passed including `files/test_attachment_api.py`; Vitest 101 passed; OpenAPI matched.
    - [x] **E17-07** — Implement authorized download endpoint with short-lived signed URLs or controlled streaming; define revocation/exposure window. Evidence: `GET /organizations/{organizationId}/files/{fileId}` returns authorized metadata without object keys. `POST .../files/{fileId}/download` requires `record.read` and CSRF, re-checks tenant/uploader/record-scope/field access, and returns a signed GET URL. Default `DOWNLOAD_URL_TTL_SECONDS` is 60; issued URLs remain valid until expiry after access is revoked. Only ready/clean files download. The uploader can read their own unattached files. Other readers need a live in-scope attachment on a readable field. Pending files return 400 to the uploader. Foreign, guessed, out-of-scope or post-unlink unauthorized IDs return 404. Owner 403; missing CSRF 403. Verified: `check.sh` exit 0, Pytest 520 passed including `files/test_download_api.py`; Vitest 101 passed; OpenAPI matched.
    - [x] **E17-08** — Ensure images and downloadable content cannot execute as application origin; set safe content type/disposition. Evidence: signed download URLs are issued on the object-storage origin, not `/api/v1`. Allowlisted types are `application/pdf`, `image/png` and `image/jpeg`; other types become `application/octet-stream`. `Content-Disposition` is always `attachment` with a sanitized filename. PDF and PNG downloads returned those types and `attachment` without `inline` or `text/html`. Verified: `check.sh` exit 0, Pytest 523 passed including `files/test_disposition.py`; Vitest 101 passed; OpenAPI matched.
    - [x] **E17-09** — Implement abandoned upload cleanup, deletion retention, orphan reconciliation and quota accounting. Evidence: initiation sets `retain_until` from `PENDING_UPLOAD_TTL_SECONDS` (default 24h). Ready unattached files use `UNATTACHED_FILE_RETENTION_SECONDS` (default 7d); rejected files use `REJECTED_FILE_RETENTION_SECONDS` (default 7d). Linking clears retention; unlink restores it when no attachments remain. `cleanup_organization_files` and `manage.py cleanup_files` delete expired unattached files and orphan objects under the tenant prefix, mark metadata deleted, and leave attached files. Organization quota counts only non-deleted rows. Soft-deleted records keep attachments until later purge. Verified: `check.sh` exit 0, Pytest 527 passed including `files/test_cleanup.py`; Vitest 101 passed; OpenAPI matched.
    - [x] **E17-10** — Test unauthorized direct object access, forged file IDs, oversize upload, malicious content, scan failure and cleanup. Evidence: `files/test_lifecycle.py` attaches a Tenant B file, then Tenant A metadata and download return 404. Anonymous object reads return 403. Guessed file IDs return 404. Oversize initiation returns 400 and creates no extra file row. An EICAR PDF is rejected and cannot download. Scanner failure keeps the file quarantined and download returns 400. A 1-second signed URL expires with 401/403. Cleanup deletes the rejected file and leaves the attached ready file. Verified: `check.sh` exit 0, Pytest 528 passed including `files/test_lifecycle.py`; Vitest 101 passed; OpenAPI matched.

## E18 — Import, export and data portability

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E07, E10, E12, E17 · **Source:** §9, §17, §19, §20.

**Acceptance / definition of done:** Users can migrate spreadsheets with preview and row errors; exports contain only authorized data and safe cells.

- [x] **US-18-01 — Preview spreadsheet imports**

    **Type:** User story · **Priority:** P0 · **Parent:** `E18` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an organization administrator, I want to map spreadsheet columns and review invalid records before import, so that migration errors are visible before data is committed.

    **Acceptance criteria (all applicable must be verified):**

    - Supported format and limits are enforced.
    - preview performs authoritative row validation and declares duplicate/upsert/atomicity policy.

    **Implementation tasks:**

    - [x] **E18-01** — Define supported CSV/XLSX formats, size/row caps, encodings, column mapping and timezone/decimal parsing rules. Evidence: `records.import_format` accepts `.csv` UTF-8/UTF-8 BOM and `.xlsx` first-sheet tables, and rejects `.xls`/`.xlsm`/`.xlsb`/`.ods`, macros, formulas, non-UTF-8 CSV, files over 10 MiB, more than 10,000 data rows, more than 100 columns and cells over 20,000 characters. XLSX parsing bounds zip entries and uncompressed size and rejects DTDs. Mapping documents are format-version-1 `{header, fieldId}` lists; every header must map to a unique writable non-system, non-attachment field. Empty cells are missing. Dates stay `YYYY-MM-DD`. Naive datetimes use the organization timezone and store UTC. Decimal strings pad to field scale and reject excess scale. Choice cells accept an option UUID or a unique active label. Shared fixture `contracts/import-format.v1.json` is checked in Python and TypeScript. Import upload/preview is E18-02. Verified: `check.sh` exit 0, Pytest 535 passed including `records/test_import_format.py`; Vitest 106 passed including `import-format.test.ts`; OpenAPI matched. US-18-01 stays open.
    - [x] **E18-02** — Implement import upload and preview without committing records; map headers to stable field IDs. Evidence: `POST /organizations/{organizationId}/entities/{entityId}/imports` requires `record.create`, CSRF and a published writable application, parses CSV/XLSX through `records.import_format`, stores an actor-owned `records_importpreview` row with FORCE RLS, suggests unique header matches to writable field IDs, and never creates records. `GET`/`PATCH /organizations/{organizationId}/imports/{importId}` return a bounded row sample and complete mapping. Hidden, system and read-only fields stay unmapped. Foreign, expired and other-actor preview IDs return 404. Verified: `check.sh` exit 0, Pytest 539 passed including `records/test_import_preview.py`; Vitest 106 passed; OpenAPI matched. US-18-01 stays open.
    - [x] **E18-03** — Validate each row through the same server record/permission service; report row/column errors and duplicate candidates. Evidence: complete import mappings parse cells with `parse_import_cell`, then run `reject_unwritable_keys`, `apply_create_defaults` and `validate_record_write`. Preview returns spreadsheet row numbers, headers, field IDs and messages for invalid cells, plus existing and in-file unique duplicate candidates without record IDs. Hidden field errors stay scrubbed. Preview still creates no records. Verified: `check.sh` exit 0, Pytest 540 passed including `records/test_import_preview.py`; Vitest 106 passed; OpenAPI matched. US-18-01 stays open.
    - [x] **E18-04** — Define create versus upsert policy, matching key, all-or-nothing versus partial mode and retry/idempotency behavior. Evidence: `contracts/import-policy.v1.json` and `records.import_policy` pin create-only writes, no upsert, no matching key, unique collisions rejected, all-or-nothing atomicity, partial mode off, non-idempotent preview upload, last-write-wins mapping PATCH, and required commit `Idempotency-Key` with same-payload replay. Preview responses return that policy. Shared fixture is checked in Python and TypeScript. Commit remains E18-05. Verified: `check.sh` exit 0, Pytest 541 passed including `records/test_import_policy.py`; Vitest 107 passed including `import-policy.test.ts`; OpenAPI matched.

- [x] **US-18-02 — Execute and monitor bounded imports**

    **Type:** User story · **Priority:** P0 · **Parent:** `E18` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an organization administrator, I want to track import progress and download row-level errors, so that large imports can be retried or cancelled safely.

    **Acceptance criteria (all applicable must be verified):**

    - Batches are tenant-scoped, status is durable and retries follow idempotency policy.
    - error reports neutralize unsafe formulas.

    **Implementation tasks:**

    - [x] **E18-05** — Implement import job persistence, progress, cancellation and bounded batches; apply tenant context on every batch. Evidence: `POST /organizations/{organizationId}/imports/{importId}/commit` requires `record.create`, CSRF, a valid mapped preview and `Idempotency-Key`, then stores an actor-owned `records_importjob` with FORCE RLS. Same key and payload replay the job; a different payload returns 409 `IDEMPOTENCY_KEY_REUSED`. Processing uses `IMPORT_BATCH_SIZE` (default 100), reconstructs tenant context on every batch, and persists `processedCount`. `GET /organizations/{organizationId}/import-jobs/{jobId}` returns durable status. `POST .../import-jobs/{jobId}/cancel` cancels queued jobs immediately and running jobs at the next batch. Failed or cancelled jobs compensate created records. `manage.py process_import_jobs` recovers queued work. Verified: `check.sh` exit 0, Pytest 546 passed including `records/test_import_jobs.py`; Vitest 103 passed; OpenAPI matched. US-18-02 stays open for E18-06.
    - [x] **E18-06** — Generate downloadable import error report; sanitize spreadsheet cells in errors as well as exported records. Evidence: `GET /organizations/{organizationId}/imports/{importId}/errors` requires `record.create` and returns an actor-owned CSV report of row errors and duplicate candidates. Report cells that start with `=`, `+`, `-`, `@`, tab or CR are prefixed with `'`. Foreign or another actor's preview IDs return 404. Preview still creates no records. Verified: `check.sh` exit 0, Pytest 546 passed including `records/test_import_errors.py`; Vitest 103 passed; OpenAPI matched.

- [x] **US-18-03 — Export records and organization data securely**

    **Type:** User story · **Priority:** P0 · **Parent:** `E18` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an organization owner, I want to download authorized records and portable tenant data, so that I can retrieve my data without leaking restricted information.

    **Acceptance criteria (all applicable must be verified):**

    - Exports use field masks, query permissions and expiring artifacts.
    - formula injection, partial failure, permission changes and cross-tenant tests pass.

    **Implementation tasks:**

    - [x] **E18-07** — Implement export selected/filtered/all permitted records using query service and field masks; cap or queue large exports. Evidence: `POST /organizations/{organizationId}/entities/{entityId}/records/export` requires `record.export` and `record.read`, CSRF, query-service scope and field masks. Modes are `selected`, `filtered` and `all`. Success returns UTF-8 CSV with `recordId` and readable field UUID columns. Hidden fields are omitted. Out-of-scope selected IDs return 404. Results above `EXPORT_MAX_ROWS` (default 1000) return 400. Seeded roles do not receive `record.export` by default. Verified: `check.sh` exit 0, Pytest 550 passed including `records/test_export_records.py`; Vitest 103 passed; OpenAPI matched. US-18-03 stays open.
    - [x] **E18-08** — Neutralize spreadsheet formula injection for dangerous cell prefixes; preserve documented data format where possible. Evidence: `records.spreadsheet.neutralize_spreadsheet_cell` and `apps/web/src/lib/spreadsheet.ts` prefix cells that start with `=`, `+`, `-`, `@`, tab or CR, including after leading spaces. Numeric integer/decimal/currency/percentage export cells matching `^-?\\d+(?:\\.\\d+)?$` keep their documented sign. Shared fixture `contracts/spreadsheet-cells.v1.json` is checked in Python and TypeScript. Verified: `check.sh` exit 0, Pytest 551 passed including `records/test_spreadsheet.py`; Vitest 104 passed including `spreadsheet.test.ts`; OpenAPI matched. US-18-03 stays open.
    - [x] **E18-09** — Protect export artifacts with authorization, expiry, audit and automatic cleanup. Evidence: record export stores an actor-owned `records_exportartifact` with FORCE RLS and returns 202. `GET /organizations/{organizationId}/exports/{exportId}` returns status. Download reauthorizes `record.export` and `record.read`, regenerates CSV under current grants and expires after `EXPORT_ARTIFACT_TTL_SECONDS` (default 3600). Expired, foreign or another actor's IDs return 404. Revoked export grants return 403. `manage.py cleanup_exports` deletes expired artifacts. Create and download are audited. Verified: `check.sh` exit 0, Pytest 555 passed including `records/test_export_artifacts.py`; Vitest 104 passed; OpenAPI matched. US-18-03 stays open.
    - [x] **E18-10** — Implement organization data export for authorized owner with documented scope, sensitive field treatment, attachments and versions. Evidence: owner `POST /organizations/{organizationId}/export` still reauthenticates and now returns documented `scope` plus masked records, schema versions, file metadata and attachments. Records and attachments require current `record.read` and `record.export`. Hidden fields are omitted. Schema versions require schema-read grants. Files omit object keys, URLs and bytes; sensitive checksums are omitted. Owner administration alone leaves those sections empty. Results above `EXPORT_MAX_ROWS` set `truncated`. Verified: `check.sh` exit 0, Pytest 557 passed including `records/test_organization_export.py`; Vitest 104 passed; OpenAPI matched. US-18-03 stays open.
    - [x] **E18-11** — Test invalid rows, duplicates, partial failure, retry, permission changes during export, cross-tenant IDs and formula injection. Evidence: `records/test_import_export_suite.py` refuses commit of invalid rows and duplicate candidates, compensates a partial unique-conflict failure, recovers a queued job with `process_queued_import_jobs` and replays the same `Idempotency-Key`. Download re-masks a field hidden after artifact creation and returns 403 after `record.export` is revoked. Foreign job, error-report and export IDs return 404. Export CSV prefixes `=CMD`. Owner organization export omits records after export grant revocation. Verified: `check.sh` exit 0, Pytest 561 passed including `records/test_import_export_suite.py`; Vitest 104 passed; OpenAPI matched.

## E19 — Durable events, notifications and background processing

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E06, E07, E10, E16 · **Source:** §12–15, §17, §20.

**Acceptance / definition of done:** A committed business transition survives worker/email failure; retry cannot duplicate the underlying business state.

- [ ] **US-19-01 — Dispatch durable tenant-aware business events**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E19` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a developer, I want to persist events with committed business writes and deliver via workers, so that process side effects survive worker or provider outages.

    **Acceptance criteria (all applicable must be verified):**

    - Outbox writes are transactional.
    - dispatcher and worker preserve validated tenant context and documented acknowledgment semantics.

    **Implementation tasks:**

    - [ ] **E19-01** — Define event envelope with event ID, type, tenant, actor, version, correlation ID and minimal non-sensitive payload.
    - [ ] **E19-02** — Implement transactional outbox for business writes/transitions that require asynchronous side effects.
    - [ ] **E19-03** — Implement durable dispatcher and worker (Celery/Redis or documented alternative); configure acknowledgements and retry semantics.
    - [ ] **E19-04** — Validate explicit tenant context and authorization assumptions at job entry; do not reuse stale HTTP/session context.

- [ ] **US-19-02 — Retry failed events without duplicate effects**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E19` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a platform operator, I want to inspect and safely replay failed background work, so that transient failures do not duplicate business outcomes.

    **Acceptance criteria (all applicable must be verified):**

    - Event/action deduplication, bounded retries, timeouts and authorized replay work.
    - external delivery limits are documented.

    **Implementation tasks:**

    - [ ] **E19-05** — Implement deduplication/idempotency keys per event/action; document exactly-once limits for external providers.
    - [ ] **E19-06** — Implement backoff, attempt limits, timeouts, dead-letter/failed-job state and authorized manual replay.

- [ ] **US-19-03 — Deliver workflow notifications reliably**

    **Type:** User story · **Priority:** P0 · **Parent:** `E19` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a business user, I want to receive relevant workflow notifications and see delivery status, so that I stay informed without exposing private data to former members.

    **Acceptance criteria (all applicable must be verified):**

    - In-app/email messages respect current membership and limits.
    - crash, restart, duplicate delivery and exhaustion tests pass.

    **Implementation tasks:**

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

- [ ] **US-20-01 — Verify tenancy and authorization controls**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E20` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a security reviewer, I want to review actual data paths for isolation and privilege bypass, so that critical security flaws block real-data operation.

    **Acceptance criteria (all applicable must be verified):**

    - Threat model covers implemented surfaces.
    - RLS, role separation, pooled connections and default-deny checks have negative-test evidence.

    **Implementation tasks:**

    - [ ] **E20-01** — Review threat model against every implemented API, background job, file path, cache, report, export and admin operation.
    - [ ] **E20-02** — Verify tenant-aware DB constraints/RLS, restricted runtime DB role, migration separation and connection-pool safety.
    - [ ] **E20-03** — Verify object-, record-, field- and action-level authorization and default-deny on all routes, including error paths.

- [ ] **US-20-02 — Harden runtime, credentials and resource limits**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E20` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a platform operator, I want to secure network/session settings and restrict execution and secrets, so that common application attacks and noisy tenants are contained.

    **Acceptance criteria (all applicable must be verified):**

    - TLS/cookies/CSRF/CORS, validation and quotas are verified.
    - privileged MFA, key rotation and least-privilege environment credentials are tested.

    **Implementation tasks:**

    - [ ] **E20-04** — Configure TLS, secure cookies, CSRF/CORS allowlists, security headers and session protections.
    - [ ] **E20-05** — Validate parameterized SQL, safe HTML output, strict input validation and bounded expression/query execution.
    - [ ] **E20-06** — Enforce login, API, import/export, upload and job rate/size/time limits; protect against noisy tenants.
    - [ ] **E20-07** — Verify MFA and secret access for privileged users; protect keys, rotate credentials and document emergency revocation.
    - [ ] **E20-08** — Configure least-privilege DB/storage/CI credentials; separate staging/production secrets and restrict network access.

- [ ] **US-20-03 — Secure files, logs, dependencies and support**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E20` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a security reviewer, I want to review sensitive data paths and privileged operations, so that uploads, diagnostics and support cannot expose private information.

    **Acceptance criteria (all applicable must be verified):**

    - Private scanning/download policy, redaction, dependency scans and audited break-glass/support controls are verified.

    **Implementation tasks:**

    - [ ] **E20-09** — Review upload malware checks, signed URL lifetime, private storage and safe content rendering.
    - [ ] **E20-10** — Redact PII/secrets from logs/errors/telemetry; review retention and role access to audit history.
    - [ ] **E20-11** — Implement dependency/secret scans, patch triage and release security checklist; record software bill of materials/licenses as needed.
    - [ ] **E20-12** — Verify audited support access, administrator override and break-glass procedure; test unauthorized use.

- [ ] **US-20-04 — Complete security release review**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E20` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a security reviewer, I want to map security requirements to evidence and residual risk, so that real customer data is accepted only when controls are adequate.

    **Acceptance criteria (all applicable must be verified):**

    - Applicable ASVS controls and manual findings have evidence and remediation.
    - critical isolation failures block release and independent review is sought before broad rollout.

    **Implementation tasks:**

    - [ ] **E20-13** — Map applicable OWASP ASVS Level 2 requirements to tests/evidence; record exclusions and reasons.
    - [ ] **E20-14** — Perform manual security testing and seek independent review before broad production rollout; document residual risks and fixes.

## E21 — Pilot template and end-to-end vertical slice

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E08–E19 as applicable · **Source:** §21, §24, §31, Vertical slice acceptance criteria.

**Acceptance / definition of done:** One purchase-request solution operates end-to-end purely from metadata with two isolated tenants and repeatable installation.

- [ ] **US-21-01 — Install a metadata-driven purchase request template**

    **Type:** User story · **Priority:** P0 · **Parent:** `E21` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to configure a reusable purchase application with roles and routing, so that a new tenant can run the same solution without custom endpoints.

    **Acceptance criteria (all applicable must be verified):**

    - Versioned template installs in an isolated tenant using generic fields, rules and roles.
    - synthetic two-tenant fixtures are available.

    **Implementation tasks:**

    - [ ] **E21-01** — Define versioned Purchase Request template with entities, fields, form layouts, views, navigation, roles and workflow configuration.
    - [ ] **E21-02** — Configure request number, requester, department, item, quantity, estimated amount, needed date, attachments and status using generic fields.
    - [ ] **E21-03** — Configure manager approval and conditional finance branch using the shared rule/transition engine; set amount threshold as metadata, not engine code.
    - [ ] **E21-04** — Seed synthetic employees, managers and finance users for two organizations; configure assignments and permissions.
    - [ ] **E21-05** — Install the template into an isolated test tenant; validate references and create published snapshot without hand-written purchase-specific endpoint.

- [ ] **US-21-02 — Prove the complete purchase workflow**

    **Type:** User story · **Priority:** P0 · **Parent:** `E21` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a pilot requester, I want to submit requests and complete every approval path safely, so that the platform demonstrates an end-to-end business process.

    **Acceptance criteria (all applicable must be verified):**

    - Both amount branches, rejection/resubmission, cancellation and invalid access are tested.
    - replay/concurrency and draft isolation behave correctly.

    **Implementation tasks:**

    - [ ] **E21-06** — Submit valid/invalid requests through generated form; verify unauthorized fields and cross-tenant submissions are blocked.
    - [ ] **E21-07** — Complete both amount branches, rejection, request changes/resubmit and cancellation; inspect task history and final audit log.
    - [ ] **E21-08** — Repeat concurrent/replayed approval and stale edit scenarios; verify atomic state and no duplicate side effects.
    - [ ] **E21-09** — Create a new unpublished draft and confirm existing runtime and workflow instances are unchanged.

- [ ] **US-21-03 — Demonstrate and validate the reusable vertical slice**

    **Type:** Business / delivery story · **Priority:** P0 · **Parent:** `E21` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a founder, I want to document a repeatable demo and collect pilot feedback, so that further development is grounded in real needs and generic engine reuse.

    **Acceptance criteria (all applicable must be verified):**

    - Demo installation, tests and artifacts are reproducible.
    - code review finds no hidden purchase-only logic in shared engines.
    - supported scope is reviewed with pilot user.

    **Implementation tasks:**

    - [ ] **E21-10** — Document installation/configuration steps, seed data, demo script and screenshots/logs; run repeatable Playwright and backend tests.
    - [ ] **E21-11** — Review code for hidden purchase-specific conditions in shared engine; extract generic capabilities if needed.
    - [ ] **E21-12** — Get pilot user's feedback against PRD; freeze supported process and avoid expanding into a full procurement suite.

## E22 — Subscription, entitlements, usage and billing

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E06, E07, E19, E21 scope · **Source:** §22–23, §17, §20, §24.

**Acceptance / definition of done:** Entitlements enforced on server; payment and expiry lifecycle is safe, with duplicate webhook tests if payment gateway is enabled.

- [ ] **US-22-01 — Define subscription plans and lifecycle**

    **Type:** User story · **Priority:** P0 · **Parent:** `E22` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an organization owner, I want to understand subscription, expiry and cancellation rules, so that billing changes preserve defined access and data rights.

    **Acceptance criteria (all applicable must be verified):**

    - Commercial/manual invoicing path and plan version model exist.
    - trial, grace, read-only and cancellation states have documented access rules.

    **Implementation tasks:**

    - [ ] **E22-01** — Define pilot commercial agreement and manual invoicing path; decide when automated payment integration becomes mandatory.
    - [ ] **E22-02** — Model plans, subscriptions, invoices, payment events and usage counters with tenant ownership and versioned price/limit definitions.
    - [ ] **E22-03** — Implement trial/pilot, active, grace, read-only, suspended and cancelled states; document access/export and retention rights.

- [ ] **US-22-02 — Enforce and display entitlements**

    **Type:** User story · **Priority:** P0 · **Parent:** `E22` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an organization owner, I want to see my plan usage and limits, so that I can manage capacity without unexpected data loss.

    **Acceptance criteria (all applicable must be verified):**

    - Server enforces concurrent quotas.
    - proposed plans are reviewed against cost assumptions.
    - owner UI reflects usage and entitlement errors.

    **Implementation tasks:**

    - [ ] **E22-04** — Implement entitlement service for users, apps, records, storage and job/request quotas; enforce concurrent usage limits transactionally where needed.
    - [ ] **E22-05** — Seed proposed Starter/Professional/Business plan configurations; validate storage, usage and support economics before public pricing.
    - [ ] **E22-06** — Implement tenant billing/usage UI, owner-only actions and entitlement error messages.

- [ ] **US-22-03 — Process and reconcile payments when enabled**

    **Type:** Business / delivery story · **Priority:** P0 · **Parent:** `E22` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a billing operator, I want to collect and reconcile payments using authorized checkout, so that subscriptions reflect verified transactions without storing card data.

    **Acceptance criteria (all applicable must be verified):**

    - Gateway-disabled scope is documented or signed verified events are deduplicated/reconciled.
    - invoicing, refunds and tax review are defined.

    **Implementation tasks:**

    - [ ] **E22-07** — If gateway enabled, use provider-hosted checkout, server-side amount/plan validation and verified signed webhooks; never store card data.
    - [ ] **E22-08** — Implement payment event deduplication, out-of-order reconciliation, renewal/cancellation and failed-payment handling.
    - [ ] **E22-09** — Implement invoice/receipt workflow, reconciliation and refund/credit procedure with accountant review of tax obligations.

- [ ] **US-22-04 — Audit billing changes and verify unit economics**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E22` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a platform operator, I want to track revenue, cost and subscription adjustments, so that commercial decisions and changes are traceable.

    **Acceptance criteria (all applicable must be verified):**

    - Admin adjustments require authorization/reason.
    - MRR and costs are tracked separately.
    - downgrade, quota race, expiry and unauthorized access tests pass.

    **Implementation tasks:**

    - [ ] **E22-10** — Implement authorized platform-admin adjustments with reason and audit; no unlogged subscription override.
    - [ ] **E22-11** — Track gross MRR, implementation fees, infrastructure, payment fees, support time and churn separately.
    - [ ] **E22-12** — Test plan downgrade, quota race, expiry, export during grace, duplicate/out-of-order events and unauthorized billing access.

## E23 — Infrastructure, deployment, observability and recovery

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E04, E06, E19; release after E20 · **Source:** §28–30, §20.

**Acceptance / definition of done:** Staging release and actual restore drill demonstrate recovery, access controls and observable failures before customer data.

- [ ] **US-23-01 — Provision isolated deployable environments**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E23` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a platform operator, I want to deploy application services with secure infrastructure, so that staging and production operate independently.

    **Acceptance criteria (all applicable must be verified):**

    - Hosting choice is cost/risk justified.
    - environment credentials, networking, TLS, database and health checks are verified.

    **Implementation tasks:**

    - [ ] **E23-01** — Choose initial hosting based on verified availability, cost, region, backups and reliability; use free resources only where risk is acceptable.
    - [ ] **E23-02** — Provision isolated local/CI/staging/production environments; configure network firewall, DNS, TLS and least-privilege access.
    - [ ] **E23-03** — Deploy web/API and PostgreSQL with health checks; add queue/worker and private object storage when required.

- [ ] **US-23-02 — Release and roll back safely**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E23` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a developer, I want to deploy immutable builds with safe migrations, so that updates can be validated and recovered.

    **Acceptance criteria (all applicable must be verified):**

    - CI/CD includes approvals and checks.
    - migration ordering, smoke checks and rollback/recovery procedure are demonstrated.

    **Implementation tasks:**

    - [ ] **E23-04** — Build CI/CD pipeline with automated checks, immutable build artifacts, environment approvals and migration ordering.
    - [ ] **E23-05** — Document safe release procedure including backward-compatible database changes, canary/smoke test and rollback/recovery path.

- [ ] **US-23-03 — Observe platform health**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E23` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a platform operator, I want to monitor errors, latency, capacity and suspicious access, so that service failures are detected without exposing tenant data.

    **Acceptance criteria (all applicable must be verified):**

    - Safe logs/metrics and meaningful alerts cover API, database, storage, queue and notifications.

    **Implementation tasks:**

    - [ ] **E23-06** — Configure structured logs, metrics and error tracking with tenant-safe identifiers and retention rules.
    - [ ] **E23-07** — Monitor API latency/errors, DB/storage capacity, queue age, notification failure, uptime and suspicious access; configure meaningful alerts.

- [ ] **US-23-04 — Restore data and manage incidents and costs**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E23` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a platform operator, I want to recover from failure and manage operational budgets, so that customer data remains recoverable and service costs are controlled.

    **Acceptance criteria (all applicable must be verified):**

    - Encrypted off-server backups restore with verified DB/object/version integrity.
    - actual RPO/RTO are measured and incident/escalation/cost procedures exist.

    **Implementation tasks:**

    - [ ] **E23-08** — Implement encrypted off-server backups for DB, configuration and objects; document retention and restore access.
    - [ ] **E23-09** — Execute restore in isolated environment; verify relational integrity, tenant separation, metadata versions, attachments and workflow history.
    - [ ] **E23-10** — Measure actual recovery point/time against 24h RPO/4h RTO targets; remediate gaps and schedule periodic drills.
    - [ ] **E23-11** — Define on-call/contact/escalation, incident triage, customer communication and postmortem workflow; avoid unsupported uptime promises.
    - [ ] **E23-12** — Estimate monthly operating costs and funding plan; set budget alerts and capacity thresholds.

## E24 — Privacy, legal, support and tenant offboarding

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E02, E06, E17–E23 · **Source:** §13, §20, §29–30.

**Acceptance / definition of done:** Appropriate customer terms/privacy reviewed and retention/export/deletion workflow tested before real-data operation.

- [ ] **US-24-01 — Define privacy, ownership and retention policies**

    **Type:** User story · **Priority:** P0 · **Parent:** `E24` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an organization owner, I want to understand how the platform processes and retains my data, so that customer obligations and data rights are clear.

    **Acceptance criteria (all applicable must be verified):**

    - Data inventory, terms, privacy/DPA and retention schedule are documented with qualified review of applicable obligations.

    **Implementation tasks:**

    - [ ] **E24-01** — Inventory data categories, purposes, retention, storage locations, subprocessors, roles and lawful/contractual obligations with qualified review.
    - [ ] **E24-02** — Draft privacy policy, terms, data-processing agreement where applicable and pilot scope/limitations; obtain professional review of applicable Indian DPDP obligations and commencement dates.
    - [ ] **E24-03** — Define customer ownership, permissible use, configuration portability, subscription cancellation and data return/deletion terms.
    - [ ] **E24-04** — Define data retention schedule for active records, deleted records, audit logs, uploads, job outputs and backups; document exceptions and legal holds if applicable.

- [ ] **US-24-02 — Export and offboard a tenant**

    **Type:** User story · **Priority:** P0 · **Parent:** `E24` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an organization owner, I want to request a verified export and controlled deletion, so that I can leave without accidental data loss or indefinite active retention.

    **Acceptance criteria (all applicable must be verified):**

    - Closure requires authorization and safeguards.
    - staged purge covers active systems and provider artifacts.
    - evidence and backup expiry limitations are documented.

    **Implementation tasks:**

    - [ ] **E24-05** — Implement verified tenant export and authorized closure/deletion request with safeguards against accidental deletion.
    - [ ] **E24-06** — Implement staged purge of tenant records, links, files, caches, jobs, search indexes and provider artifacts; document backup expiry limitations.
    - [ ] **E24-07** — Record deletion/export audit and completion evidence without retaining purged personal data unnecessarily.

- [ ] **US-24-03 — Establish customer support and incident governance**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E24` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a platform operator, I want to operate documented support, incident and licensing processes, so that customer issues are handled within known boundaries.

    **Acceptance criteria (all applicable must be verified):**

    - Incident notification decisions, support scope and operator runbooks are reviewed.
    - independent IP and dependency licensing are checked before release.

    **Implementation tasks:**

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

- [ ] **US-25-01 — Build traceable automated verification**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E25` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a QA engineer, I want to maintain deterministic fixtures and layered automated tests, so that core engine behavior is repeatable and regressions are visible.

    **Acceptance criteria (all applicable must be verified):**

    - Traceability maps tasks/gaps/tests.
    - unit, component, PostgreSQL/API and property-based checks have reproducible fixtures/seeds and actual output.

    **Implementation tasks:**

    - [ ] **E25-01** — Create QA traceability matrix linking task IDs, source G/T IDs, acceptance criteria and automated/manual evidence.
    - [ ] **E25-02** — Define reusable tenant/role/schema/workflow fixtures and deterministic synthetic dataset generation.
    - [ ] **E25-03** — Add unit tests for field types, expression evaluator, state machine, unique normalization, permissions and subscription policies.
    - [ ] **E25-04** — Add component tests for form runtime, designer inputs, grids, accessibility interactions and errors.
    - [ ] **E25-05** — Add API and PostgreSQL integration tests for tenant constraints, RLS, transactions, migration, concurrent writes and file/import/export authorization.
    - [ ] **E25-06** — Add property-based tests for invalid/random schemas, rules, query ASTs and workflow graphs; retain seeds for reproducing failures.

- [ ] **US-25-02 — Verify end-to-end and security journeys**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E25` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a QA engineer, I want to test critical user flows and negative access scenarios, so that functional and security regressions block release.

    **Acceptance criteria (all applicable must be verified):**

    - Playwright journeys and negative tests execute.
    - scan findings are triaged and remediation is regression-tested.

    **Implementation tasks:**

    - [ ] **E25-07** — Add Playwright journeys for registration, tenant switch, app setup, publish, request/approval, permissions and error recovery.
    - [ ] **E25-08** — Run security negative tests and dependency scans; track remediation and verify fixes through regression tests.

- [ ] **US-25-03 — Measure representative performance**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E25` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a QA engineer, I want to benchmark documented multi-tenant data and traffic, so that latency claims are supported by measurements.

    **Acceptance criteria (all applicable must be verified):**

    - Load includes 100k records per test entity and 10–20 synthetic tenants.
    - API/grid p95 is reported against targets with query-plan tuning as needed.

    **Implementation tasks:**

    - [ ] **E25-09** — Define load profile (concurrency, data distribution, request mix, hardware), seed 100,000 records per test entity and 10–20 synthetic tenants; measure p95 API/grid latency.
    - [ ] **E25-10** — Measure normal record API p95 against 500ms and common grid p95 against 1s under documented test load; report failures and tune with query plans.

- [ ] **US-25-04 — Verify accessibility and localization**

    **Type:** User story · **Priority:** P0 · **Parent:** `E25` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a business user, I want to use the application on supported devices and in my locale, so that forms and records remain usable across environments.

    **Acceptance criteria (all applicable must be verified):**

    - Browser/mobile matrix and applicable WCAG checks are recorded.
    - date, decimal, timezone and translation behavior pass documented cases.

    **Implementation tasks:**

    - [ ] **E25-11** — Test current supported Chrome/Edge/Firefox/Safari targets and mobile viewport widths; document unsupported combinations.
    - [ ] **E25-12** — Verify keyboard navigation, focus, labels, contrast, screen-reader semantics and applicable WCAG 2.2 AA criteria; log fixes.
    - [ ] **E25-13** — Verify date/time, decimal/currency formatting, tenant timezone and externalized translation keys; include midnight and DST fixtures where relevant.

- [ ] **US-25-05 — Exercise recovery and certify the release**

    **Type:** Technical enabler · **Priority:** P0 · **Parent:** `E25` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a QA engineer, I want to record actual results for every applicable release test, so that go/no-go decisions use evidence rather than assumptions.

    **Acceptance criteria (all applicable must be verified):**

    - Restore/job/deployment recovery exercises run.
    - release severity thresholds and all applicable T/X outcomes are recorded.
    - unshipped features remain disabled.

    **Implementation tasks:**

    - [ ] **E25-14** — Run backup/restore, job crash, queue retry and failed deployment recovery exercises with evidence.
    - [ ] **E25-15** — Define pass/fail release criteria, severity thresholds, regression cadence and test report template; attach actual logs only after running checks.
    - [ ] **E25-16** — Execute and record all applicable source acceptance cases in Appendix B; explicitly block or mark deferred features not shipped.

## E26 — Pilot onboarding, commercial launch and customer feedback

**Priority:** P0 · **Owner:** Founder · **Prerequisites:** E01, E21–E25 · **Source:** §21–23, §31–32.

**Acceptance / definition of done:** At least one safely onboarded paying pilot completes a real process; evidence supports a go/no-go decision for broader release.

- [ ] **US-26-01 — Onboard a paid pilot safely**

    **Type:** User story · **Priority:** P0 · **Parent:** `E26` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a pilot customer, I want to configure, migrate and train my users, so that my approved workflow can operate with real data.

    **Acceptance criteria (all applicable must be verified):**

    - Written scope/pricing exists.
    - security/privacy/recovery gates precede migration.
    - data reconciliation, training and UAT results are documented.

    **Implementation tasks:**

    - [ ] **E26-01** — Agree pilot success criteria, pricing, data scope, support boundaries and responsibilities in writing before onboarding.
    - [ ] **E26-02** — Configure tenant and template for first customer; map roles, workflow threshold and existing spreadsheet fields with customer approval.
    - [ ] **E26-03** — Import approved customer data only after security/privacy/recovery gates; reconcile counts and sample records against source.
    - [ ] **E26-04** — Train requester, manager, finance and administrator using role-specific quick-start materials.
    - [ ] **E26-05** — Run pilot UAT covering common, exception and permission scenarios; record customer sign-off or open defects.

- [ ] **US-26-02 — Measure customer value and commercial viability**

    **Type:** Business / delivery story · **Priority:** P0 · **Parent:** `E26` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a founder, I want to track process outcomes, usage, feedback and support costs, so that I can improve the product based on actual economics.

    **Acceptance criteria (all applicable must be verified):**

    - Baseline and pilot results, privacy-aware metrics, prioritized feedback and revenue/support cost review are recorded.

    **Implementation tasks:**

    - [ ] **E26-06** — Measure baseline versus actual process time, manual steps, errors, usage, support minutes and onboarding time.
    - [ ] **E26-07** — Set up privacy-aware product analytics for activation, first completed workflow, active organizations, paid conversion and retention.
    - [ ] **E26-08** — Track feedback with severity, affected tenants, reproduction, priority and customer impact; avoid one-off code forks.
    - [ ] **E26-09** — Review implementation fee collection, monthly subscription, costs and support burden; revise pricing and scope using actual unit economics.

- [ ] **US-26-03 — Decide whether to launch commercially**

    **Type:** Business / delivery story · **Priority:** P0 · **Parent:** `E26` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a product owner, I want to evaluate pilot conversions and release readiness, so that broader rollout proceeds only when evidence justifies it.

    **Acceptance criteria (all applicable must be verified):**

    - Three commitments are sought and actual conversion recorded.
    - launch checklist, support/rollback criteria and customer/test gate evidence support signed go/no-go.

    **Implementation tasks:**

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

- [ ] **US-27-01 — Configure organization structure and custom access**

    **Type:** User story · **Priority:** P1 · **Parent:** `E27` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an organization administrator, I want to manage workspaces, branches, branding and roles, so that the platform reflects my organizational structure.

    **Acceptance criteria (all applicable must be verified):**

    - Workspace scoping and subdomain resolution enforce membership.
    - custom role changes cannot escalate unauthorized access.

    **Implementation tasks:**

    - [ ] **E27-01** — Add multiple workspaces, workspace membership, departments and branches with scoped policies.
    - [ ] **E27-02** — Implement tenant branding and subdomains with server membership checks and safe routing.
    - [ ] **E27-03** — Support custom roles and permission editor with effective-access preview; prevent privilege escalation.

- [ ] **US-27-02 — Build advanced forms and formulas**

    **Type:** User story · **Priority:** P1 · **Parent:** `E27` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to design richer forms, relationships and computed fields, so that I can model complex business data independently.

    **Acceptance criteria (all applicable must be verified):**

    - Drag/drop and advanced layout preserve draft state.
    - relational integrity and formula cycle/decimal semantics are verified.

    **Implementation tasks:**

    - [ ] **E27-04** — Add drag-and-drop form layout, tabs/accordions, repeatable groups, multistep forms, undo/redo and autosave/draft recovery.
    - [ ] **E27-05** — Add dynamic lookup filtering and more advanced relationship types (many-to-many, subtables and rollups) with relational integrity.
    - [ ] **E27-06** — Implement formula arithmetic, conditional, string/date functions, computed fields and dependency/cycle detection with decimal-safe results.

- [ ] **US-27-03 — Design advanced views and workflows visually**

    **Type:** User story · **Priority:** P1 · **Parent:** `E27` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to configure Kanban/calendar/dashboard and workflow graphs, so that I can customize business interfaces without code.

    **Acceptance criteria (all applicable must be verified):**

    - Views respect permissions.
    - graph serialization/publishing is validated with keyboard-accessible alternatives.

    **Implementation tasks:**

    - [ ] **E27-07** — Add list, Kanban, calendar and dashboard views; support grid grouping, inline edit, conditional formatting, aggregates and user preferences as justified.
    - [ ] **E27-08** — Add visual workflow editor with safe graph serialization, validation, keyboard alternatives and version-aware publishing.

- [ ] **US-27-04 — Reuse configurations and self-serve onboarding**

    **Type:** User story · **Priority:** P1 · **Parent:** `E27` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to clone, move and upgrade applications with guidance, so that I can adopt templates without losing customizations.

    **Acceptance criteria (all applicable must be verified):**

    - Package import remaps IDs and rejects foreign references.
    - upgrade preview preserves overrides.
    - onboarding/localization and configuration diagnostics are tested.

    **Implementation tasks:**

    - [ ] **E27-09** — Implement application clone, import/export package and dependency graph; preserve stable references via remapping and validate tenant boundaries.
    - [ ] **E27-10** — Implement template configuration portability and upgrade previews; define version/override merge policy, protect customer customizations.
    - [ ] **E27-11** — Externalize translations and provide tested English/Malayalam onboarding where demand justifies it.
    - [ ] **E27-12** — Build guided onboarding, in-app help, support portal and configuration diagnostics; measure time to first published application.

## E28 — V1 advanced workflows, automation and reporting

**Priority:** P1 · **Owner:** Founder · **Prerequisites:** E16, E19, E27 relevant metadata contracts · **Source:** §10–12, §20, §24.

**Acceptance / definition of done:** Configurable automations and advanced approvals are bounded, auditable and replay-safe; reporting respects all data permissions.

- [ ] **US-28-01 — Configure advanced approval routing**

    **Type:** User story · **Priority:** P1 · **Parent:** `E28` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a manager, I want to use parallel approvals, delegation and escalation, so that complex review chains meet documented deadlines.

    **Acceptance criteria (all applicable must be verified):**

    - Quorum and completion semantics are deterministic.
    - reassignment and SLA calculations respect membership, business calendar and timezone.

    **Implementation tasks:**

    - [ ] **E28-01** — Add parallel approval branches, quorum rules, manager hierarchy resolution and deterministic completion semantics.
    - [ ] **E28-02** — Implement delegation/reassignment, reminders, escalation and SLA deadlines with business calendar/timezone rules.

- [ ] **US-28-02 — Build bounded configurable automations**

    **Type:** User story · **Priority:** P1 · **Parent:** `E28` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to publish trigger-condition-action rules and inspect runs, so that repetitive business work runs safely.

    **Acceptance criteria (all applicable must be verified):**

    - Versioned automation validates allowed triggers/actions.
    - loop and resource limits, run logs, retries and compensation prevent uncontrolled or duplicate effects.

    **Implementation tasks:**

    - [ ] **E28-03** — Define versioned automation trigger-condition-action metadata and visual/basic editor with publication validation.
    - [ ] **E28-04** — Implement record create/update/field-change, workflow transition, scheduled, expiry, manual and incoming-webhook triggers as supported.
    - [ ] **E28-05** — Implement allowlisted actions: notify/email, create/update record, assign task, call authorized webhook and generate report.
    - [ ] **E28-06** — Implement dependency/loop detection, event depth caps, execution count/time limits, per-tenant quotas and paused/disabled states.
    - [ ] **E28-07** — Implement automation run history, per-action status, retry/replay controls, transactional actions and compensation for partial external failures.

- [ ] **US-28-03 — Connect external systems securely**

    **Type:** User story · **Priority:** P1 · **Parent:** `E28` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an integration administrator, I want to configure signed webhooks and restricted connections, so that external automation can exchange data safely.

    **Acceptance criteria (all applicable must be verified):**

    - Replay/signature checks, secret rotation and encrypted scoped credentials work.
    - SSRF and unsafe redirect/DNS/IP cases are blocked.

    **Implementation tasks:**

    - [ ] **E28-08** — Implement webhook endpoint authentication, signature/timestamp verification, replay protection, secret rotation, delivery log and retry.
    - [ ] **E28-09** — Implement SSRF-safe outbound requests with destination allowlist, DNS/IP checks, redirects policy, timeouts and egress controls.
    - [ ] **E28-10** — Add integration connections with encrypted secrets and narrowly scoped access; test revocation and secret redaction.

- [ ] **US-28-04 — Report and reuse the workflow platform**

    **Type:** User story · **Priority:** P1 · **Parent:** `E28` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a business owner, I want to use authorized dashboards and additional application templates, so that I can monitor outcomes across more use cases.

    **Acceptance criteria (all applicable must be verified):**

    - Reports prevent hidden-field inference.
    - expense/document templates reuse generic engine.
    - automation and parallel-approval tests pass before exposure.

    **Implementation tasks:**

    - [ ] **E28-11** — Implement dashboard/report builder for authorized counts, grouping and filters; block hidden-field inference through aggregates.
    - [ ] **E28-12** — Create Expense Approvals and Document Tracker templates on same engine; measure reuse and standard setup time.
    - [ ] **E28-13** — Run T25 recursion and webhook/partial-execution/parallel-approval tests before exposing new automation.

## E29 — V2 connected Business OS

**Priority:** P2 · **Owner:** Founder · **Prerequisites:** E27–E28 and validated demand · **Source:** §5–12, §24, §21.

**Acceptance / definition of done:** Cross-application data, advanced views and integrations are introduced only when real customer use cases justify them.

- [ ] **US-29-01 — Connect applications and workflows**

    **Type:** User story · **Priority:** P2 · **Parent:** `E29` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application builder, I want to share entities and orchestrate cross-app processes, so that business data and approvals remain consistent across apps.

    **Acceptance criteria (all applicable must be verified):**

    - Ownership/dependency checks and permission propagation are explicit.
    - version and failure handling protect cross-app workflows.

    **Implementation tasks:**

    - [ ] **E29-01** — Implement cross-application entity sharing and references with explicit ownership, permissions and dependency impact analysis.
    - [ ] **E29-02** — Add cross-application and sub-workflow orchestration with version compatibility and failure handling.

- [ ] **US-29-02 — Collect external submissions and richer data**

    **Type:** User story · **Priority:** P2 · **Parent:** `E29` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an external user, I want to submit authorized public or portal forms, so that customers and vendors can participate safely.

    **Acceptance criteria (all applicable must be verified):**

    - Scoped access, consent and anti-abuse controls are tested.
    - supported rich fields pass security/privacy review and upload protections.

    **Implementation tasks:**

    - [ ] **E29-03** — Add public forms and external customer/vendor portals with scoped identity, consent, anti-abuse controls and safe file upload.
    - [ ] **E29-04** — Add rich text, structured JSON, signature, address/location and API-backed/QR/barcode fields where required; review security/privacy per field type.

- [ ] **US-29-03 — Extend visual views and branded access**

    **Type:** User story · **Priority:** P2 · **Parent:** `E29` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an organization owner, I want to use advanced views and verified custom domains, so that the workspace supports richer operations and branding.

    **Acceptance criteria (all applicable must be verified):**

    - Advanced views/reporting meet authorized workload needs.
    - custom domain ownership/TLS and takeover protections are verified.

    **Implementation tasks:**

    - [ ] **E29-05** — Add gallery, timeline and Gantt views, advanced reporting and workload-specific indexing or projections.
    - [ ] **E29-06** — Implement custom domains with verified ownership, TLS and tenant resolution; prevent domain takeover.

- [ ] **US-29-04 — Expand the connected business catalog**

    **Type:** Business / delivery story · **Priority:** P2 · **Parent:** `E29` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a product owner, I want to release reusable CRM, HR and inventory configurations and integrations, so that the platform grows based on validated business demand.

    **Acceptance criteria (all applicable must be verified):**

    - Generic engine remains separate from templates.
    - quotas, support and portability are documented.
    - cross-app permission/performance/migration checks pass.

    **Implementation tasks:**

    - [ ] **E29-07** — Extend CRM, HR, inventory and other business templates incrementally; keep generic engine logic separate from template metadata.
    - [ ] **E29-08** — Expand API keys, integrations, webhooks, usage pricing and portability with documented quotas and support policy.
    - [ ] **E29-09** — Validate cross-application permission propagation, query performance and migration/rollback under larger customer workloads.

## E30 — V3 enterprise and ecosystem capabilities

**Priority:** P3 · **Owner:** Founder · **Prerequisites:** E29 and demonstrated enterprise demand · **Source:** §5–12, §24.

**Acceptance / definition of done:** Enterprise capabilities have a business case, security review, support capacity and independently defined acceptance tests.

- [ ] **US-30-01 — Provide enterprise identity and governance**

    **Type:** User story · **Priority:** P3 · **Parent:** `E30` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an enterprise administrator, I want to use federated identity and stronger environment controls, so that the platform can meet justified enterprise requirements.

    **Acceptance criteria (all applicable must be verified):**

    - Tenant-bound SSO and recovery are tested.
    - governance and any dedicated isolation option have documented operational requirements.

    **Implementation tasks:**

    - [ ] **E30-01** — Implement enterprise SAML/OIDC SSO with tenant binding, identity lifecycle, account recovery and tested configuration.
    - [ ] **E30-02** — Design stronger governance, environment promotion, approval controls, custom audit retention and enterprise reporting.
    - [ ] **E30-03** — Implement dedicated infrastructure/isolation options only with measurable customer requirement and supported operations model.

- [ ] **US-30-02 — Introduce governed orchestration and extensions**

    **Type:** User story · **Priority:** P3 · **Parent:** `E30` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As an application developer, I want to extend the platform through controlled components and templates, so that advanced customization does not compromise runtime security.

    **Acceptance criteria (all applicable must be verified):**

    - BPMN semantics and migration are reviewed before introduction.
    - SDK sandbox, template trust/licensing/dependencies and upgrades are tested.
    - arbitrary code remains prohibited.

    **Implementation tasks:**

    - [ ] **E30-04** — Add advanced BPMN/orchestration features only after documenting required semantics; avoid replacing proven state-machine runtime without migration plan.
    - [ ] **E30-05** — Implement custom page builder, pivot views, extension/component SDK and permissioned sandbox model; no unrestricted customer code execution.
    - [ ] **E30-06** — Design template marketplace with versioning, publisher trust, licensing, moderation, dependency checks and upgrade policy.

- [ ] **US-30-03 — Establish enterprise delivery and partner operations**

    **Type:** Business / delivery story · **Priority:** P3 · **Parent:** `E30` · **Dependencies:** inherit epic prerequisites; refine cross-story dependencies before sprint commitment.

    **Story:** As a founder, I want to define partner delivery and realistic enterprise commitments, so that the ecosystem remains commercially and operationally sustainable.

    **Acceptance criteria (all applicable must be verified):**

    - Partner agreements, support/security responsibilities and qualified SLA/DR/scaling review precede contractual commitments.

    **Implementation tasks:**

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
- [x] **T03 — Unauthorized file request.** Setup/action: Private object attached to B; attempt metadata and download as A. Expected: Access denied. Implementation: E17. Evidence: `files/test_lifecycle.py` attaches a ready Tenant B file, then Tenant A `GET` metadata and `POST` download return 404. Anonymous object reads return 403. Guessed IDs and a Tenant B file ID in Tenant A return 404. `files/test_download_api.py` also hides files from another employee outside record scope and after unlink. Verified: `check.sh` exit 0, Pytest 528 passed.
- [ ] **T04 — Submit hidden restricted field.** Setup/action: Raw PATCH/create sends restricted field; assert no write. Expected: Rejected. Implementation: E07/E10/E14.
- [ ] **T05 — Concurrent duplicate unique value.** Setup/action: Two concurrent transactions create same normalized unique value. Expected: Only one succeeds. Implementation: E10.
- [ ] **T06 — Simultaneous approvals.** Setup/action: Two concurrent authorized approval requests; count state/events/tasks. Expected: One valid transition. Implementation: E16.
- [ ] **T07 — Repeated approval API request.** Setup/action: Replay identical idempotency key; compare stored effects. Expected: No duplicate effects. Implementation: E16.
- [ ] **T08 — Invalid workflow state.** Setup/action: Publish definition with unreachable or invalid state references. Expected: Publication blocked. Implementation: E16.
- [ ] **T09 — Active workflow edited.** Setup/action: Start version 1; publish version 2; complete original task. Expected: Existing instance unaffected. Implementation: E11/E16.
- [ ] **T10 — Required field omitted.** Setup/action: Omit required field in direct API; assert validation and no row. Expected: Validation error. Implementation: E10/E13.
- [ ] **T11 — Field renamed.** Setup/action: Rename field label; read old record and evaluate old references. Expected: Historical data preserved. Implementation: E09/E11. Partial evidence: `entities/test_field_rename.py` keeps stored values, query filters and rule references after a label change and leaves the published snapshot unchanged until the next publish. After a compatible publish, GET still returns the stored value and the record keeps its previous `schemaVersionId` until the next successful write. Current schema reads overlay the new label.
- [ ] **T12 — Referenced field deleted.** Setup/action: Attempt delete/archive of field referenced by rule/form. Expected: Dependency protection applied. Implementation: E11. Partial evidence: archive of a field referenced by another field rule or a form layout returns 409 `DEPENDENCY_EXISTS`, and the Studio editor disables Archive. View blocking remains later work.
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
- [ ] **T23 — Unpublished configuration accessed.** Setup/action: Attempt runtime access to new unpublished version and preview writes. Expected: Production access blocked. Implementation: E08/E14. Partial evidence: unpublished and archived applications reject record writes while historical record reads remain; default preview uses synthetic samples, POST preview returns 405, live preview is read-only and denied without `record.read`, and preview does not change stored records. Runtime unpublished-configuration access remains E14.
- [ ] **T24 — Invalid expression.** Setup/action: Send invalid expression/type/operator/depth; assert safe rejection. Expected: Safely rejected. Implementation: E13.
- [ ] **T25 — Recursive automation.** Setup/action: Create automation triggering itself; verify capped execution and failure log. Expected: Execution limit enforced. Implementation: E28.
- [x] **T26 — Oversized file upload.** Setup/action: Attempt upload over configured size limit; verify no usable object. Expected: Rejected. Implementation: E17. Evidence: upload initiation with a declared size above `MAX_UPLOAD_BYTES` returns 400 and creates no file row. `files/test_lifecycle.py` repeats that check after other files exist. Finalize rejects a stored object whose size differs from the declaration and marks the file rejected. Verified: `check.sh` exit 0, Pytest 528 passed including `files/test_upload_api.py` and `files/test_lifecycle.py`.
- [ ] **T27 — Approved record modified.** Setup/action: PATCH approved record with configured reapproval/lock policy. Expected: Workflow policy enforced. Implementation: E16.
- [ ] **T28 — Approver deactivated.** Setup/action: Deactivate assigned approver; try completion; check exception and reassignment. Expected: Exception policy applied. Implementation: E16.
- [ ] **T29 — Duplicate payment webhook.** Setup/action: Replay signed payment webhook/event ID; verify one subscription effect. Expected: Subscription updated once. Implementation: E22.
- [ ] **T30 — Tenant quota exceeded.** Setup/action: Exceed tenant quota including parallel creates; verify bounded rejection. Expected: Controlled rejection without data loss. Implementation: E20/E22.

## Additional verification scenarios (derived from source gaps and implementation details)

- [x] **X01 — RLS connection reuse.** Run sequential A/B requests on pooled connection; verify tenant context reset and restricted role cannot bypass RLS. Evidence: `tenancy/test_rls.py` runtime role is non-superuser/`NOBYPASSRLS`, FORCE RLS is on current tenancy tables, missing context returns zero rows, a reused runtime connection does not keep the previous tenant, and simultaneous runtime connections keep separate tenant membership sets. `tenancy/test_two_tenant.py` sequential A/B organization requests do not leak the other tenant. Verified: `check.sh` exit 0, Pytest 148 passed. Record/file/search reuse remains open until those features exist.
- [ ] **X02 — Builder vs production data.** Grant configuration-only access; verify schema edits are allowed but records, values, export and attachment content are denied. Partial evidence: a configuration-only builder can load synthetic preview and is denied live preview and record reads; attachment list/link and file download of live records are denied for users without `record.read`/`record.update`. Export remains later work.
- [ ] **X03 — Indirect field disclosure.** Filter, sort, group, count or calculate with restricted field; verify policy prevents inference. Partial evidence: HTTP query rejects hidden-field filter, sort and select without naming the field ID, search ignores hidden searchable values, counts stay inside tenant and record scope, and lookup search omits hidden labels. Group and formula queries remain later work.
- [ ] **X04 — Schema migration dry run.** Introduce incompatible type/required field; validate error list and block publication until migration succeeds. Partial evidence: `GET .../schema-changes` classifies incompatible draft changes. `POST .../migrations/preview` reports invalid rows, unique collisions and suggested backfill without record IDs. Explicit approval does not publish. Direct publish of incompatible drafts returns 409 `MIGRATION_REQUIRED`. Approved execution with invalid rows leaves the previous published version in place and keeps reads on the previous published schema. Successful execution pins live records to the new schema. `applications/test_schema_evolution.py` covers failed scale conversion, new required field backfill and failed publication.
- [ ] **X05 — Migration failure/recovery.** Interrupt migration after partial work; resume or recover without publishing inconsistent schema. Partial evidence: failed execution leaves the previous published version in place. `GET .../migrations/recovery` reports the active version, schema-pin and unique consistency without record IDs. `GET .../migrations/history` records the failed attempt, actor, progress and reconciliation counts, then a later successful retry. Retry after stored rows satisfy the draft publishes a new version. Compatible rollback after unique migration returns 400. Local `verify-local-restore.sh` dumped and restored the synthetic database into a throwaway database with matching table and record counts. An injected failure after unique rebuild rolls back the published pointer and keeps schema pins consistent. Concurrent record update and migration execute serialize on the application lock. Process-kill interruption remains later work.
- [ ] **X06 — Deleted option history.** Remove dropdown option from new version; old record remains readable with historical value. Partial evidence: option rename or archive keeps the stored UUID; GET returns the historical option ID; new writes reject archived option IDs. After a compatible field archive and republish, GET still returns the archived field value and a later write retains it.
- [ ] **X07 — Recycle bin restore.** Delete a record then occupy its unique key; restore must fail safely or resolve per policy.
- [ ] **X08 — Lookup delete/cycle.** Delete referenced target and create disallowed circular link; verify configured constraints.
- [ ] **X09 — Amount boundary.** Run 49,999.99 / 50,000 / 50,000.01 INR; only last requires finance step.
- [ ] **X10 — Workflow full lifecycle.** Exercise request changes, reject/resubmit, withdraw and self-approval denial; ensure pending tasks cleaned up.
- [ ] **X11 — No approver.** Configure role without eligible members; exception queue, no silent approval.
- [ ] **X12 — Outbox crash windows.** Crash before commit and after commit before dispatch; only committed events deliver, duplicate effects controlled.
- [ ] **X13 — Date and decimal semantics.** Test UTC midnight, date-only display, tenant timezone, null and precision; no floating point drift in authoritative calculations.
- [x] **X14 — Session and CSRF.** Attempt revoked session, invalid CSRF and replayed password-reset token; reject. Evidence: `identity/test_session_api.py` logout and expired sessions return 401, login without CSRF returns 403; `identity/test_password_reset_api.py` replayed reset tokens return 400 and reset without CSRF returns 403. Verified: `check.sh` exit 0, Pytest 133 passed.
- [ ] **X15 — Support access.** Attempt admin data read without explicit scoped grant; deny and audit appropriate events.
- [x] **X16 — File lifecycle.** Attempt forged file ID, scan failure, expired signed link and orphan cleanup; enforce private access. Evidence: `files/test_lifecycle.py` returns 404 for a guessed file ID, keeps a failed scan quarantined, expires a 1-second signed URL, and cleanup deletes a rejected file while the attached ready file remains. Anonymous object reads return 403. `files/test_cleanup.py` also removes orphan keys under one tenant prefix. Verified: `check.sh` exit 0, Pytest 528 passed.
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

## Suggested story issue template

```markdown
### [US-EE-SS] Story title
Epic / priority / release:
Actor / goal / benefit:
Dependencies / scope exclusions:
Acceptance criteria:
- [ ] Given / When / Then or measurable outcome
Implementation tasks:
- [ ] E##-## — task
Test IDs / gap IDs:
Estimate / actual effort:
Evidence / PRs / blockers:
Status: Open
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

# Architecture Decision Records (ADRs)

**Status:** ADR-001 through ADR-009 accepted by the founder on 2026-12-30. ADR-010 is proposed for the custom user model. ADR-011 is proposed for MFA secret encryption. Implementation and test evidence remain outstanding until the related epics complete. Never treat an accepted ADR as tested product functionality.

E03-13 record: the required technology choices and rejected alternatives are captured as ADRs. Shared database + RLS is ADR-002. JSONB versus EAV/table-per-entity is ADR-003. Persistent state machine versus BPMN is ADR-005. Deferred Redis/Celery and minimal infrastructure is ADR-007 and ADR-008. Modular monolith versus microservices is ADR-001. Session authentication is ADR-006. Immutable publication is ADR-004. Pinned runtimes are ADR-009.

| ADR | Decision | Trace |
|---|---|---|
| [ADR-001](0001-modular-monolith.md) | Modular monolith and metadata-driven runtime | E03-01, E03-02, E03-13 |
| [ADR-002](0002-tenancy.md) | Shared database with tenant-scoped rows and RLS | E03-03, E03-07, E06, E07 |
| [ADR-003](0003-dynamic-data.md) | Hybrid relational metadata and JSONB dynamic records | E03-05, E03-06, E09–E12 |
| [ADR-004](0004-publication-and-migrations.md) | Immutable publication and controlled schema evolution | E03-04, E03-09, E08, E11 |
| [ADR-005](0005-rules-and-workflows.md) | Typed expressions and persistent state machine | E03-08, E13, E16 |
| [ADR-006](0006-authentication.md) | Same-origin revocable session authentication | E03-10, E05–E07 |
| [ADR-007](0007-durable-events.md) | Transactional outbox and at-least-once jobs | E03-08, E03-11, E16, E19 |
| [ADR-008](0008-infrastructure-and-scope.md) | Minimal infrastructure and assisted commercial MVP | E02, E04, E21–E26 |
| [ADR-009](0009-pinned-runtimes-and-packages.md) | Pinned runtimes and packages for repository initialization | E04-03, E04-04 |
| [ADR-010](0010-global-email-identity.md) | Global email identity and account states | E05-01 |
| [ADR-011](0011-mfa-secret-encryption.md) | Encrypt MFA TOTP secrets at rest | E05-07 |

## ADR template

```markdown
# ADR-NNN — Title
Status: Proposed | Accepted | Superseded | Rejected
Date / owner / reviewers:
Trace: story/task IDs
## Context
## Decision
## Alternatives considered
## Consequences and risks
## Verification / acceptance
## Review record
```

If an accepted ADR changes a contract, update the PRD/SDD/API/data/security/test docs and related tasks together. Preserve old ADRs and link superseding decisions.

# ADR-005 — Typed expressions and persistent state machine

- **Status:** Accepted
- **Date:** 2026-12-30 planning baseline
- **Owner:** Founder / reviewer to be assigned
- **Trace:** E03-08, E13, E16 in [TODO](../../TODO.md)

## Context

Pilot needs reliable sequential conditional approval, not arbitrary process execution.

## Decision proposal

Versioned typed AST, allowlisted deterministic operators, backend authoritative. Persistent finite-state workflow, canonical transactional transition service, guarded branches, current approver eligibility and pinned versions; reject ambiguous/no guard matches.

## Alternatives considered

Arbitrary JS/Python: execution and security risk. Full BPMN orchestration: too broad for first pilot. UI-only workflow: bypassable.

## Consequences and risks

Define exact null/decimal semantics, concurrency, terminal/revision policy and bounded evaluation. Parallel/quorum/subworkflow later.

## Verification / acceptance

Shared TS/Python rule fixtures, threshold edges, double-approval, rejection/withdrawal, no-approver and version-pinning tests.

## Review record

- [x] Confirm assumptions and alternatives against actual requirements.
- [x] Review security, migration, cost and operational implications.
- [x] Accept, reject or supersede; record reviewer/date and update dependent documents.
- [ ] Attach actual implementation/test evidence when available.

Accepted 2026-12-30 by the founder. Status change records architecture acceptance only; implementation and test evidence remain outstanding until the related epics complete.

See [system design](../SYSTEM_DESIGN.md), [security](../SECURITY.md) and [test plan](../TEST_PLAN.md).

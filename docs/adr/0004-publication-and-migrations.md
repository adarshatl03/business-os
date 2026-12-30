# ADR-004 — Immutable publication and controlled schema evolution

- **Status:** Accepted
- **Date:** 2026-12-30 planning baseline
- **Owner:** Founder / reviewer to be assigned
- **Trace:** E03-04, E03-09, E08, E11 in [TODO](../../TODO.md)

## Context

Draft changes must not alter live applications or active workflows.

## Decision proposal

Stable logical IDs; immutable version snapshots; atomic published pointer; validate dependencies and migration compatibility before publication. Pin running workflow definitions/rules; use maintenance mode and staged recovery for incompatible migrations.

## Alternatives considered

Live mutable config: simple but breaks runtime consistency. Blind rollback to old snapshot: unsafe with transformed data.

## Consequences and risks

Storage/version complexity, dependency scanning and migration tooling required. Re-publish only compatible snapshot; block active-instance invalidation.

## Verification / acceptance

Concurrent publish, field rename/archive, migration interruption, historical option and workflow pinning tests.

## Review record

- [x] Confirm assumptions and alternatives against actual requirements.
- [x] Review security, migration, cost and operational implications.
- [x] Accept, reject or supersede; record reviewer/date and update dependent documents.
- [ ] Attach actual implementation/test evidence when available.

Accepted 2026-12-30 by the founder. Status change records architecture acceptance only; implementation and test evidence remain outstanding until the related epics complete.

See [system design](../SYSTEM_DESIGN.md), [security](../SECURITY.md) and [test plan](../TEST_PLAN.md).

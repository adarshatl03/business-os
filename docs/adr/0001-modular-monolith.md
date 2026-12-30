# ADR-001 — Modular monolith and metadata-driven runtime

- **Status:** Accepted
- **Date:** 2026-12-30 planning baseline
- **Owner:** Founder / reviewer to be assigned
- **Trace:** E03-01, E03-02, E03-13 in [TODO](../../TODO.md)

## Context

Solo founder needs reusable business capabilities without distributed operational complexity.

## Decision proposal

One Django API modular monolith, Next.js Studio/runtime, module-owned data/services, shared transaction boundaries. Use one web app and worker processes; customer templates configure generic services.

## Alternatives considered

Microservices: independent scaling but distributed transactions, tracing and deployment complexity. Hardcoded vertical apps: fast first demo but defeats reusable platform.

## Consequences and risks

Clear module interfaces and architecture tests/reviews required. Revisit splitting only when measured scaling, ownership or isolation demands it.

## Verification / acceptance

Demonstrate purchase and second generic entity without purchase-specific engine logic; test transaction boundaries.

## Review record

- [x] Confirm assumptions and alternatives against actual requirements.
- [x] Review security, migration, cost and operational implications.
- [x] Accept, reject or supersede; record reviewer/date and update dependent documents.
- [ ] Attach actual implementation/test evidence when available.

Accepted 2026-12-30 by the founder. Status change records architecture acceptance only; implementation and test evidence remain outstanding until the related epics complete.

See [system design](../SYSTEM_DESIGN.md), [security](../SECURITY.md) and [test plan](../TEST_PLAN.md).

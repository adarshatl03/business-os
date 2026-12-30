# ADR-009 — Pinned runtimes and packages for repository initialization

- **Status:** Accepted
- **Date:** 2026-12-30
- **Owner:** Founder / reviewer to be assigned
- **Trace:** E04-03, E04-04 in [TODO](../../TODO.md)

## Context

E04 requires mutually compatible supported versions. The local environment currently provides Python 3.14.4, Node 24.24.0 and npm 11.21.3. WSL Docker integration is disabled; Docker Desktop on Windows can run Compose through the Windows engine. FormixUI `0.0.8` was audited and found outdated for this stack.

## Decision proposal

- Python 3.14 with Django 6.1.4 and Django REST Framework 3.18.3
- PostgreSQL via `psycopg` 3.3.2 when a database is available
- Node 24 with Next.js 16.5.3, React 19.3.1, TypeScript strict, Tailwind CSS 4.3.3
- React Hook Form 7.94.0, Zod 4.6.7, TanStack Query 5.109.0, TanStack Table 8.21.3
- npm lockfile for the web app; pip pins for the API
- Internal `@businessos/formix-ui` adapter rewritten for React Hook Form; public FormixUI `0.0.8` is not vendored
- Zustand omitted until designer state requires it
- Redis/Celery remain deferred per ADR-007

## Alternatives considered

- Django 5.2 LTS: compatible with older Python, but this machine is on Python 3.14 and Django 6.1 officially supports 3.14
- pnpm/yarn: available on the Windows side, but the Linux environment used npm successfully
- Vendor public FormixUI `0.0.8`: MIT and founder-owned, but Vite/Formik/Yup and 66 open issues make it incompatible with the pinned Next.js / React Hook Form / Zod 4 stack

## Consequences and risks

SQLite may be used only for local process bootstrap when `DATABASE_URL` is unset. Integration tests still require PostgreSQL.

## Verification / acceptance

`manage.py check`, Django health tests, `npm run lint`, TypeScript, and `next build` on the pinned lockfiles.

## Review record

- [x] Confirm assumptions and alternatives against actual requirements.
- [x] Review security, migration, cost and operational implications.
- [x] Accept, reject or supersede; record reviewer/date and update dependent documents.
- [ ] Attach actual implementation/test evidence when available.

Accepted 2026-12-30 by the founder. Status change records architecture acceptance only; implementation and test evidence remain outstanding until the related epics complete.

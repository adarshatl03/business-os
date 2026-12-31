# Founder-side blockers

This checklist is only for decisions, access, accounts and legal/commercial work that engineering cannot complete on the founder's behalf. Tick an item after you have done it. Historical items that were already answered are ticked with the recorded decision.

Engineering work such as E06-12 record/export isolation tests is not listed here.

## How to use

- Leave an item unchecked until you have completed it.
- After you tick an item, tell the agent so TODO evidence can be updated if needed.
- Do not treat a tick here as a TODO completion unless the related TODO acceptance criteria are also met.

## Historical blockers already answered

- [x] Confirm the repository license is proprietary. Recorded: `LICENSE` is proprietary.
- [x] Confirm FormixUI reuse rights. Recorded: FormixUI is your public MIT project at `https://github.com/adarshatl03/FormixUI`; reuse or rewrite is authorized.
- [x] Confirm FormixUI consumption model. Recorded: do not depend on the `formix-ui` package; copy the needed native-control source into `apps/web/src/vendor/formix-ui`.
- [x] Accept ADR-001 through ADR-009. Recorded: accepted 2026-12-30.
- [x] Provide the private Git remote. Recorded: `git@github.com:adarshatl03/business-os.git`.
- [x] Confirm Docker availability for local Postgres. Recorded: Docker Desktop is available. WSL integration was initially off; scripts fell back to the Windows engine. Ubuntu WSL integration was enabled on 2026-12-30.
- [x] Confirm synthetic-only development data. Recorded: no real customer records, employer code or production databases in the repo, tests or logs.
- [x] Confirm no deploy and no real-data release without explicit authorization.

## Open now

These currently block repository protection, CI evidence, local DB repair, or architecture sign-off.

- [ ] **E04-01 branch protection.** Enable branch protection on `develop`/`main` in GitHub. Recorded from the public API on 2026-12-31: repository is public; ruleset `protect-develop-main` is active on `develop` and `main` with deletion restricted, force-push blocked, and pull request required. Tick this box yourself. Required CI checks should wait until Actions is green.
- [ ] **Install or authorize GitHub admin tooling.** `gh` is still unauthenticated. Public repository and Actions pages are readable without it. Authenticate `gh` if you want the agent to open pull requests.
- [ ] **Authorize commit of the current tree.** You asked to commit and push. Identity, tenancy, RLS, UI, operator lifecycle, MFA hardening and secret-encryption work was committed and pushed as `3b3b8f9`. This request includes the later CI Fernet-key derivation, invalid-key fail-closed, default-deny API permissions, staging CSRF/TLS settings, CSP headers, `fieldId` validation errors, staging/production proxy SSL awareness, HttpOnly CSRF cookies and API `Cache-Control: no-store`.
- [ ] **Authorize push after commit.** You asked to push. `3b3b8f9` is on `origin/develop`. GitHub Actions for E04-10 still need a readable Actions result.
- [ ] **Set local Git author identity if you want commits under your name.** This environment currently has no `user.name` or `user.email` in Git config. Do not ask the agent to write Git config unless you explicitly want that.
- [ ] **Authorize local database reset if you want the default `businessos` database repaired.** The local Compose database still has `InconsistentMigrationHistory` and no tenancy tables. Reset is destructive and requires `RESET_CONFIRM=yes infrastructure/scripts/reset-local.sh`. Isolated `businessos_e2e` is the reliable migrate target until then.
- [ ] **Accept, reject or supersede ADR-010.** Custom email identity is implemented, but [ADR-010](adr/0010-global-email-identity.md) is still Proposed.
- [ ] **Accept, reject or supersede ADR-011.** MFA TOTP secrets are encrypted with a pinned `cryptography` package, but [ADR-011](adr/0011-mfa-secret-encryption.md) is still Proposed.
- [ ] **Confirm E02-08 FormixUI audit.** [FORMIXUI_AUDIT.md](FORMIXUI_AUDIT.md) records the copy-source decision. Tick E02-08 in TODO only after you accept that audit.
- [x] **Optional: enable Docker Desktop WSL integration.** Enabled for Ubuntu on 2026-12-30. Native `/usr/bin/docker` works in a fresh WSL login shell. Existing sessions may still need a new terminal for `docker` group membership.

## Founder decisions still needed before real customer data

- [ ] **E02-07 employment / IP review.** Confirm side-work, IP ownership, and that only personal accounts, code and equipment are used.
- [ ] **E02-09 permitted pilot data classes.** Exclude high-risk identity, bank and medical documents unless separately approved.
- [ ] **E02-10 PRD review.** [PRD](PRD.md) is still proposed and needs founder and pilot-customer review.
- [ ] **Privileged MFA product rule after tenant roles exist.** Current privileged rule is `is_staff` or `is_superuser`. Real-data release still requires completed privileged enrollment.
- [ ] **Approve real-data release gates.** No customer data until isolation, authorization, backup/restore, privacy and operational gates are evidenced and you sign off.
- [ ] **Customer terms and privacy review.** Required before real-data operation. See E24.

## Discovery, commercial and later founder work

These do not block current synthetic engineering, but they block Gate A and later commercial release.

- [ ] **E01-01 to E01-03** ICP, 50-prospect list and interview script.
- [ ] **E01-04 to E01-08** interviews, redacted process samples, competitor comparison, differentiation evidence and willingness-to-pay.
- [ ] **E01-09 to E01-13** prototype demos, price tests, pilot commitments and go/no-go.
- [ ] **E02-01 to E02-06** personas, journeys, assisted MVP scope, release classification, P0-versus-pilot conflicts, and manual configuration responsibilities.
- [ ] **E02-11 to E02-12** backlog ownership/change control and 12 hours/week capacity re-estimate after the first vertical slice.
- [ ] **GATE-A** founder approval of discovery evidence and PRD.
- [ ] **Working product name.** BusinessOS is still a working name, not a finalized brand.
- [ ] **Hosting, region, domain, TLS and backup provider.** Open in [DEPLOYMENT.md](DEPLOYMENT.md). No deploy without your authorization.
- [ ] **Transactional email provider and from-address.** Local/dev currently uses console/locmem mail.
- [ ] **Billing model.** Manual billing versus later gateway; no live payments without separate approval.
- [ ] **Staging/production secrets and operator access.** Separate from local placeholders; founder-controlled.

## Not founder blockers

These remain engineering or later-epic work:

- Remaining E06-12 record-join and record/file export isolation tests, because those features are not implemented yet. Current tenant metadata export isolation tests exist.
- E07 permission engine
- Metadata runtime, workflows, files and notifications
- Local quality-gate failures after `check.sh` / `e2e.sh` regressions

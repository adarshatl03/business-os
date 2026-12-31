# ADR-011 — Encrypt MFA TOTP secrets at rest

- **Status:** Accepted
- **Date:** 2026-12-31
- **Owner:** Founder
- **Trace:** E05-07 in [TODO](../../TODO.md)

## Context

Privileged MFA is implemented with TOTP. Verification needs the original secret, so recovery-code digests are not enough. The identity table previously stored `mfa_secret` as plaintext. The pinned API stack did not include an encryption library.

## Decision

- Pin `cryptography==51.0.1` with `cffi==2.1.1` and `pycparser==3.12`
- Encrypt TOTP secrets with Fernet using `IDENTITY_MFA_FERNET_KEY`
- Return the plaintext secret only during enrollment
- Keep recovery codes as digests
- Fail closed if the key is missing, invalid, or the stored value cannot be decrypted

## Alternatives considered

- Derive the Fernet key from `DJANGO_SECRET_KEY`: simpler local setup, but secret-key rotation would disable every authenticator
- Leave secrets in plaintext until real-data release: avoids a new dependency, but a database leak would expose privileged authenticators
- django-cryptography or a KMS: extra moving parts before hosting is chosen

## Consequences and risks

Losing or rotating `IDENTITY_MFA_FERNET_KEY` without re-encrypting stored secrets requires operator MFA reset. Local and deployed environments must set a valid Fernet key. Tests derive a key from `DJANGO_SECRET_KEY` in `config.settings_test`. GitHub Actions e2e derives a throwaway key when `CI=true` and the Fernet key is unset.

## Verification / acceptance

Enrollment stores ciphertext, TOTP login still succeeds, plaintext and tampered values fail closed, and `check.sh` passes on the pinned package.

## Review record

- [x] Confirm assumptions and alternatives against actual requirements.
- [x] Review security, migration, cost and operational implications.
- [x] Accept, reject or supersede; record reviewer/date and update dependent documents.
- [x] Attach actual implementation/test evidence when available.

Accepted 2026-12-31 by the founder. Status change records architecture acceptance of Fernet encryption for MFA TOTP secrets.

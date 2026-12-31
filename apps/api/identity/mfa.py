from __future__ import annotations

import secrets
from datetime import timedelta
from urllib.parse import quote

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from identity.mfa_crypto import decrypt_mfa_secret, encrypt_mfa_secret
from identity.models import MfaChallenge, MfaRecoveryCode, User
from identity.sessions import revoke_user_sessions
from identity.tokens import digest_token, generate_token
from identity.totp import generate_totp_secret, verify_totp

SAFE_MFA_FAILURE = "The authentication code is invalid or expired."
RECOVERY_CODE_COUNT = 8


class MfaFailed(Exception):
    pass


class MfaAlreadyEnabled(Exception):
    pass


def current_mfa_secret(user: User) -> str:
    return decrypt_mfa_secret(user.mfa_secret)


def user_requires_mfa_challenge(user: User) -> bool:
    return bool(user.mfa_enabled and current_mfa_secret(user))


def issue_mfa_challenge(user: User) -> str:
    now = timezone.now()
    MfaChallenge.objects.filter(user=user, used_at__isnull=True).update(used_at=now)
    raw_token = generate_token()
    MfaChallenge.objects.create(
        user=user,
        token_digest=digest_token(raw_token),
        expires_at=now + timedelta(seconds=settings.IDENTITY_MFA_CHALLENGE_TTL_SECONDS),
    )
    return raw_token


def start_mfa_enrollment(user: User) -> dict[str, str]:
    if user_requires_mfa_challenge(user):
        raise MfaAlreadyEnabled("MFA is already enabled.")
    secret = generate_totp_secret()
    user.mfa_secret = encrypt_mfa_secret(secret)
    user.mfa_enabled = False
    user.mfa_confirmed_at = None
    user.save(update_fields=["mfa_secret", "mfa_enabled", "mfa_confirmed_at", "updated_at"])
    label = quote(user.email)
    return {
        "secret": secret,
        "otpauthUrl": f"otpauth://totp/BusinessOS:{label}?secret={secret}&issuer=BusinessOS",
    }


def _issue_recovery_codes(user: User) -> list[str]:
    MfaRecoveryCode.objects.filter(user=user).delete()
    codes = [secrets.token_hex(4) for _ in range(RECOVERY_CODE_COUNT)]
    MfaRecoveryCode.objects.bulk_create(
        [MfaRecoveryCode(user=user, code_digest=digest_token(code)) for code in codes]
    )
    return codes


def disable_mfa(user: User) -> int:
    """Clear MFA material and revoke sessions after an out-of-band operator reset."""
    with transaction.atomic():
        user.mfa_enabled = False
        user.mfa_secret = ""
        user.mfa_confirmed_at = None
        user.save(update_fields=["mfa_enabled", "mfa_secret", "mfa_confirmed_at", "updated_at"])
        MfaRecoveryCode.objects.filter(user=user).delete()
        MfaChallenge.objects.filter(user=user).delete()
    return revoke_user_sessions(user)


def confirm_mfa_enrollment(*, user: User, code: str) -> list[str]:
    if user_requires_mfa_challenge(user):
        raise MfaAlreadyEnabled("MFA is already enabled.")
    secret = current_mfa_secret(user)
    if not secret or not verify_totp(secret, code):
        raise MfaFailed(SAFE_MFA_FAILURE)
    with transaction.atomic():
        user.mfa_enabled = True
        user.mfa_confirmed_at = timezone.now()
        user.save(update_fields=["mfa_enabled", "mfa_confirmed_at", "updated_at"])
        return _issue_recovery_codes(user)


def _consume_recovery_code(user: User, code: str) -> bool:
    digest = digest_token(code.strip().lower())
    updated = MfaRecoveryCode.objects.filter(
        user=user, code_digest=digest, used_at__isnull=True
    ).update(used_at=timezone.now())
    return updated == 1


def verify_mfa_code(*, user: User, code: str) -> bool:
    if not user_requires_mfa_challenge(user):
        return True
    if not isinstance(code, str) or not code.strip():
        return False
    stripped = code.strip()
    if verify_totp(current_mfa_secret(user), stripped):
        return True
    return _consume_recovery_code(user, stripped)


def complete_mfa_challenge(*, raw_challenge: str, code: str) -> User:
    if not isinstance(raw_challenge, str) or not raw_challenge.strip():
        raise MfaFailed(SAFE_MFA_FAILURE)
    digest = digest_token(raw_challenge.strip())
    now = timezone.now()
    with transaction.atomic():
        challenge = (
            MfaChallenge.objects.select_for_update()
            .select_related("user")
            .filter(token_digest=digest)
            .first()
        )
        if (
            challenge is None
            or challenge.used_at is not None
            or challenge.expires_at <= now
            or not challenge.user.is_active
            or not user_requires_mfa_challenge(challenge.user)
        ):
            raise MfaFailed(SAFE_MFA_FAILURE)
        user = challenge.user
        totp_ok = verify_totp(current_mfa_secret(user), code.strip())
        recovery_ok = False if totp_ok else _consume_recovery_code(user, code)
        if not totp_ok and not recovery_ok:
            raise MfaFailed(SAFE_MFA_FAILURE)
        challenge.used_at = now
        challenge.save(update_fields=["used_at"])
        return user

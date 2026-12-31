"""Validate the MFA Fernet key used to encrypt TOTP secrets."""

from __future__ import annotations

from cryptography.fernet import Fernet
from django.core.exceptions import ImproperlyConfigured

INVALID_FERNET_KEY_MESSAGE = "IDENTITY_MFA_FERNET_KEY is not a valid Fernet key."


def require_identity_mfa_fernet_key(key: str, *, missing_message: str) -> str:
    value = (key or "").strip()
    if not value:
        raise ImproperlyConfigured(missing_message)
    try:
        Fernet(value.encode("ascii"))
    except (ValueError, TypeError) as exc:
        raise ImproperlyConfigured(INVALID_FERNET_KEY_MESSAGE) from exc
    return value

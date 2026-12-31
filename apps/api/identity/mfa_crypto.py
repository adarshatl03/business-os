from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured


def _fernet() -> Fernet:
    key = getattr(settings, "IDENTITY_MFA_FERNET_KEY", "")
    if not isinstance(key, str) or not key.strip():
        raise ImproperlyConfigured("IDENTITY_MFA_FERNET_KEY must be set to encrypt MFA secrets.")
    try:
        return Fernet(key.strip().encode("ascii"))
    except (ValueError, TypeError) as exc:
        raise ImproperlyConfigured("IDENTITY_MFA_FERNET_KEY is not a valid Fernet key.") from exc


def encrypt_mfa_secret(secret: str) -> str:
    if not secret:
        return ""
    return _fernet().encrypt(secret.encode("ascii")).decode("ascii")


def decrypt_mfa_secret(stored: str) -> str:
    if not stored:
        return ""
    try:
        return _fernet().decrypt(stored.encode("ascii")).decode("ascii")
    except InvalidToken, ValueError:
        return ""

from __future__ import annotations

from django.core.exceptions import ValidationError

from identity.mfa import user_requires_mfa_challenge, verify_mfa_code
from identity.models import User

SAFE_REAUTH_FAILURE = "Reauthentication failed."


class ReauthenticationFailed(Exception):
    pass


def reauthenticate(*, actor: User, password: str, totp_code: str | None = None) -> None:
    if not isinstance(password, str) or not password or not actor.check_password(password):
        raise ReauthenticationFailed(SAFE_REAUTH_FAILURE)
    if user_requires_mfa_challenge(actor):
        if not isinstance(totp_code, str) or not totp_code.strip():
            raise ValidationError({"totpCode": "Enter an authentication code."})
        if not verify_mfa_code(user=actor, code=totp_code):
            raise ReauthenticationFailed(SAFE_REAUTH_FAILURE)

from __future__ import annotations

import hashlib
import hmac
import secrets

from django.conf import settings


def generate_token() -> str:
    return secrets.token_urlsafe(32)


def digest_token(raw_token: str) -> str:
    return hmac.new(
        settings.SECRET_KEY.encode("utf-8"),
        raw_token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()

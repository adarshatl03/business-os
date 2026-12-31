"""Require explicit CSRF trusted origins in deployed environments."""

from __future__ import annotations

import os

from django.core.exceptions import ImproperlyConfigured


def require_csrf_trusted_origins(*, missing_message: str) -> list[str]:
    origins = [
        origin.strip()
        for origin in os.environ.get("CSRF_TRUSTED_ORIGINS", "").split(",")
        if origin.strip()
    ]
    if not origins:
        raise ImproperlyConfigured(missing_message)
    return origins

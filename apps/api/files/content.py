from __future__ import annotations

from django.core.exceptions import ValidationError

MAGIC_PREFIXES = {
    "application/pdf": (b"%PDF",),
    "image/png": (b"\x89PNG\r\n\x1a\n",),
    "image/jpeg": (b"\xff\xd8\xff",),
}


def verify_declared_content(*, content_type: str, payload: bytes) -> None:
    prefixes = MAGIC_PREFIXES.get(content_type)
    if prefixes is None:
        raise ValidationError({"contentType": "This file type is not allowed."})
    if not any(payload.startswith(prefix) for prefix in prefixes):
        raise ValidationError({"contentType": "The uploaded bytes do not match the declared type."})

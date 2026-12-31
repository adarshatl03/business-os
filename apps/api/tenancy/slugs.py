"""Organization slug normalization. Slugs identify tenants; they are not authorization."""

from __future__ import annotations

import re

from django.core.exceptions import ValidationError

SLUG_MAX_LENGTH = 63
_SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def normalize_slug(value: str) -> str:
    if not isinstance(value, str):
        raise ValidationError("Enter a valid organization slug.", code="invalid_slug")
    normalized = value.strip().lower()
    if (
        not normalized
        or len(normalized) > SLUG_MAX_LENGTH
        or not _SLUG_PATTERN.fullmatch(normalized)
    ):
        raise ValidationError(
            "Use lowercase letters, numbers and single hyphens.",
            code="invalid_slug",
        )
    return normalized

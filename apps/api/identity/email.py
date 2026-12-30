"""Email identity normalization for global accounts."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.core.validators import EmailValidator

EMAIL_MAX_LENGTH = 254
_email_validator = EmailValidator()


def normalize_email(value: str) -> str:
    """Return the unique identity form of an email address.

    Policy: strip surrounding whitespace and casefold the entire address.
    Local-part case is not preserved because account identity is case-insensitive.
    """
    if not isinstance(value, str):
        raise ValidationError("Enter a valid email address.", code="invalid_email")
    normalized = value.strip().casefold()
    if not normalized:
        raise ValidationError("Enter a valid email address.", code="invalid_email")
    if len(normalized) > EMAIL_MAX_LENGTH:
        raise ValidationError("Enter a valid email address.", code="invalid_email")
    _email_validator(normalized)
    return normalized

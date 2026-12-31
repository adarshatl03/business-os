from __future__ import annotations

import re
from typing import Any
from urllib.parse import urlparse

from django.core.exceptions import ValidationError
from django.core.validators import EmailValidator

TEXT_FAMILY = ("text", "multiline", "email", "url", "phone")
TEXT_CONFIG_KEYS = {"minLength", "maxLength", "trim", "pattern"}
PATTERN_MAX_LENGTH = 200
_UNSAFE_PATTERN = re.compile(r"(\([^)]*[+*][^)]*\))[+*{]|[+*]{2,}")
TEXT_LIMITS = {
    "text": {"default_max": 200, "cap": 500, "trim_default": True},
    "multiline": {"default_max": 5000, "cap": 20000, "trim_default": False},
    "email": {"default_max": 254, "cap": 254, "trim_default": True},
    "url": {"default_max": 2048, "cap": 2048, "trim_default": True},
    "phone": {"default_max": 32, "cap": 32, "trim_default": True},
}
_PHONE_ALLOWED = re.compile(r"^\+?[0-9()\-\s]+$")
_EMAIL_VALIDATOR = EmailValidator()


def is_text_family(field_type: str) -> bool:
    return field_type in TEXT_FAMILY


def normalize_text_configuration(field_type: str, configuration: Any) -> dict[str, Any]:
    if not is_text_family(field_type):
        raise ValidationError({"field_type": "Text-family validation requires a text type."})
    if configuration in (None, ""):
        configuration = {}
    if not isinstance(configuration, dict):
        raise ValidationError({"configuration": "Configuration must be an object."})
    unknown = sorted(set(configuration) - TEXT_CONFIG_KEYS)
    if unknown:
        raise ValidationError(
            {"configuration": "Text fields only accept minLength, maxLength, trim and pattern."}
        )
    limits = TEXT_LIMITS[field_type]
    min_length = configuration.get("minLength", 0)
    max_length = configuration.get("maxLength", limits["default_max"])
    trim = configuration.get("trim", limits["trim_default"])
    if not isinstance(min_length, int) or isinstance(min_length, bool) or min_length < 0:
        raise ValidationError({"configuration": "minLength must be a non-negative integer."})
    if not isinstance(max_length, int) or isinstance(max_length, bool) or max_length < 1:
        raise ValidationError({"configuration": "maxLength must be a positive integer."})
    if max_length > limits["cap"]:
        raise ValidationError({"configuration": "maxLength exceeds the type limit."})
    if min_length > max_length:
        raise ValidationError({"configuration": "minLength cannot exceed maxLength."})
    if not isinstance(trim, bool):
        raise ValidationError({"configuration": "trim must be a boolean."})
    if field_type == "multiline" and trim:
        raise ValidationError({"configuration": "Multiline fields do not trim values."})
    normalized = {"minLength": min_length, "maxLength": max_length, "trim": trim}
    if "pattern" in configuration and configuration["pattern"] not in (None, ""):
        if field_type not in {"text", "multiline"}:
            raise ValidationError({"configuration": "Pattern is only allowed on text fields."})
        normalized["pattern"] = normalize_text_pattern(configuration["pattern"])
    return normalized


def normalize_text_pattern(pattern: Any) -> str:
    if not isinstance(pattern, str) or not pattern:
        raise ValidationError({"configuration": "Pattern must be a non-empty string."})
    if len(pattern) > PATTERN_MAX_LENGTH:
        raise ValidationError({"configuration": "Pattern exceeds the maximum length."})
    if _UNSAFE_PATTERN.search(pattern):
        raise ValidationError({"configuration": "Pattern uses an unsafe repeated group."})
    try:
        re.compile(pattern)
    except re.error as exc:
        raise ValidationError({"configuration": "Enter a valid pattern."}) from exc
    return pattern


def canonicalize_text_value(field_type: str, configuration: dict[str, Any], value: str) -> str:
    if configuration.get("trim", TEXT_LIMITS[field_type]["trim_default"]):
        return value.strip()
    return value


def validate_text_value(
    *,
    field_type: str,
    configuration: dict[str, Any],
    value: Any,
    required: bool = False,
) -> str | None:
    if value is None:
        if required:
            raise ValidationError({"value": "This field is required."})
        return None
    if not isinstance(value, str):
        raise ValidationError({"value": "Text values must be strings."})
    canonical = canonicalize_text_value(field_type, configuration, value)
    if canonical == "":
        if required:
            raise ValidationError({"value": "This field is required."})
        return canonical
    length = len(canonical)
    if length < configuration["minLength"] or length > configuration["maxLength"]:
        raise ValidationError({"value": "Text length is outside the configured limits."})
    pattern = configuration.get("pattern")
    if isinstance(pattern, str) and re.fullmatch(pattern, canonical) is None:
        raise ValidationError({"value": "Text does not match the configured pattern."})
    if field_type == "text" and ("\n" in canonical or "\r" in canonical):
        raise ValidationError({"value": "Single-line text cannot contain line breaks."})
    if field_type == "email":
        try:
            _EMAIL_VALIDATOR(canonical)
        except ValidationError as exc:
            raise ValidationError({"value": "Enter a valid email address."}) from exc
    if field_type == "url":
        parsed = urlparse(canonical)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or " " in canonical:
            raise ValidationError({"value": "Enter an http or https URL."})
    if field_type == "phone":
        digits = re.sub(r"\D", "", canonical)
        if not _PHONE_ALLOWED.fullmatch(canonical) or not 7 <= len(digits) <= 15:
            raise ValidationError({"value": "Enter a valid phone number."})
    return canonical


def validate_text_field_definition(
    *,
    field_type: str,
    configuration: Any,
    default_value: Any,
    required: bool,
) -> dict[str, Any]:
    normalized = normalize_text_configuration(field_type, configuration)
    if default_value is not None:
        validate_text_value(
            field_type=field_type,
            configuration=normalized,
            value=default_value,
            required=required,
        )
    return normalized

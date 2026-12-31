from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from entities.choice_fields import (
    MULTI_CHOICE_TYPES,
    canonical_option_id,
    is_boolean_type,
    is_choice_family,
    validate_boolean_value,
)
from entities.date_fields import is_date_family, validate_date_family_value
from entities.lookup_fields import canonical_lookup_id, is_lookup_family
from entities.numeric_fields import is_numeric_family, validate_numeric_value
from entities.system_fields import is_system_family
from entities.text_fields import is_text_family, validate_text_value

MISSING = object()


def canonical_field_id(value: Any) -> str:
    if not isinstance(value, str):
        raise ValidationError({"data": "Record keys must be field UUID strings."})
    try:
        return str(UUID(value))
    except ValueError as exc:
        raise ValidationError({"data": "Record keys must be field UUID strings."}) from exc


def field_state(payload: dict[str, Any], field_id: str) -> str:
    canonical_id = canonical_field_id(field_id)
    if canonical_id not in payload:
        return "missing"
    if payload[canonical_id] is None:
        return "null"
    return "value"


def _canonicalize_choice_value(*, field_type: str, value: Any) -> str | list[str]:
    if field_type in MULTI_CHOICE_TYPES:
        if not isinstance(value, list):
            raise ValidationError({"value": "Multi-choice values must be a list of option IDs."})
        canonical: list[str] = []
        seen: set[str] = set()
        for item in value:
            option_id = canonical_option_id(item)
            if option_id in seen:
                raise ValidationError({"value": "Multi-choice values cannot repeat option IDs."})
            seen.add(option_id)
            canonical.append(option_id)
        return canonical
    return canonical_option_id(value)


def canonicalize_field_value(
    *,
    field_type: str,
    configuration: dict[str, Any] | None,
    value: Any,
) -> Any:
    if value is None:
        return None
    config = {} if configuration is None else configuration
    if is_text_family(field_type):
        return validate_text_value(
            field_type=field_type,
            configuration=config,
            value=value,
            required=False,
        )
    if is_numeric_family(field_type):
        return validate_numeric_value(
            field_type=field_type,
            configuration=config,
            value=value,
            required=False,
        )
    if is_date_family(field_type):
        return validate_date_family_value(
            field_type=field_type,
            configuration=config,
            value=value,
            required=False,
        )
    if is_boolean_type(field_type):
        return validate_boolean_value(value=value, required=False)
    if is_choice_family(field_type):
        return _canonicalize_choice_value(field_type=field_type, value=value)
    if is_lookup_family(field_type):
        return canonical_lookup_id(value)
    if is_system_family(field_type):
        raise ValidationError({"data": "System fields are assigned by the server."})
    if field_type == "attachment":
        raise ValidationError({"data": "Attachment values wait on the file service."})
    raise ValidationError({"data": "Enter a supported field type."})


def canonicalize_record_payload(
    *,
    fields: list[dict[str, Any]],
    payload: Any,
) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValidationError({"data": "Record data must be an object."})
    by_id = {canonical_field_id(field["id"]): field for field in fields}
    canonical: dict[str, Any] = {}
    for raw_key, value in payload.items():
        field_id = canonical_field_id(raw_key)
        field = by_id.get(field_id)
        if field is None:
            raise ValidationError({"data": "Record keys must match configured field IDs."})
        if field_id in canonical:
            raise ValidationError({"data": "Record keys must be unique after UUID normalization."})
        canonical[field_id] = canonicalize_field_value(
            field_type=field["type"],
            configuration=field.get("configuration"),
            value=value,
        )
    return canonical

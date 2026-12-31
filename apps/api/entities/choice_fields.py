from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

CHOICE_FAMILY = ("dropdown", "radio", "checkbox_group", "multi_select")
MULTI_CHOICE_TYPES = ("checkbox_group", "multi_select")
BOOLEAN_TYPE = "boolean"


def is_choice_family(field_type: str) -> bool:
    return field_type in CHOICE_FAMILY


def is_boolean_type(field_type: str) -> bool:
    return field_type == BOOLEAN_TYPE


def normalize_empty_configuration(configuration: Any, *, field_type: str) -> dict[str, Any]:
    if configuration in (None, ""):
        configuration = {}
    if not isinstance(configuration, dict):
        raise ValidationError({"configuration": "Configuration must be an object."})
    if configuration:
        raise ValidationError(
            {"configuration": f"{field_type} fields do not accept extra configuration keys."}
        )
    return {}


def canonical_option_id(value: Any) -> str:
    if not isinstance(value, str):
        raise ValidationError({"value": "Choice values must be option UUID strings."})
    try:
        return str(UUID(value))
    except ValueError as exc:
        raise ValidationError({"value": "Choice values must be option UUID strings."}) from exc


def _active_option_ids(field) -> set[str]:  # type: ignore[no-untyped-def]
    from entities.models import EntityFieldOption

    if field is None or field.pk is None:
        return set()
    return {
        str(option_id)
        for option_id in EntityFieldOption.objects.filter(
            field=field,
            status=EntityFieldOption.Status.ACTIVE,
        ).values_list("id", flat=True)
    }


def _existing_option_ids(field) -> set[str]:  # type: ignore[no-untyped-def]
    from entities.models import EntityFieldOption

    if field is None or field.pk is None:
        return set()
    return {
        str(option_id)
        for option_id in EntityFieldOption.objects.filter(field=field).values_list("id", flat=True)
    }


def _historical_option_ids(previous: Any) -> set[str]:
    if previous in (None, ""):
        return set()
    values = previous if isinstance(previous, list) else [previous]
    found: set[str] = set()
    for item in values:
        try:
            found.add(canonical_option_id(item))
        except ValidationError:
            continue
    return found


def validate_boolean_value(*, value: Any, required: bool = False) -> bool | None:
    if value is None:
        if required:
            raise ValidationError({"value": "This field is required."})
        return None
    if not isinstance(value, bool):
        raise ValidationError({"value": "Boolean values must be JSON booleans."})
    return value


def validate_choice_value(
    *,
    field_type: str,
    field,
    value: Any,
    required: bool = False,
    previous: Any = None,
) -> str | list[str] | None:
    if value is None:
        if required:
            raise ValidationError({"value": "This field is required."})
        return None
    allowed = _active_option_ids(field) | (
        _historical_option_ids(previous) & _existing_option_ids(field)
    )
    if field_type in MULTI_CHOICE_TYPES:
        if not isinstance(value, list):
            raise ValidationError({"value": "Multi-choice values must be a list of option IDs."})
        canonical: list[str] = []
        seen: set[str] = set()
        for item in value:
            option_id = canonical_option_id(item)
            if option_id in seen:
                raise ValidationError({"value": "Multi-choice values cannot repeat option IDs."})
            if option_id not in allowed:
                raise ValidationError({"value": "Choice values must use active option IDs."})
            seen.add(option_id)
            canonical.append(option_id)
        if required and not canonical:
            raise ValidationError({"value": "This field is required."})
        return canonical
    option_id = canonical_option_id(value)
    if option_id not in allowed:
        raise ValidationError({"value": "Choice values must use active option IDs."})
    return option_id


def validate_boolean_field_definition(
    *,
    configuration: Any,
    default_value: Any,
    required: bool,
) -> dict[str, Any]:
    normalized = normalize_empty_configuration(configuration, field_type="boolean")
    if default_value is not None:
        validate_boolean_value(value=default_value, required=required)
    return normalized


def validate_choice_field_definition(
    *,
    field_type: str,
    field,
    configuration: Any,
    default_value: Any,
    required: bool,
) -> dict[str, Any]:
    if not is_choice_family(field_type):
        raise ValidationError({"field_type": "Choice-family validation requires a choice type."})
    normalized = normalize_empty_configuration(configuration, field_type=field_type)
    if default_value is not None:
        validate_choice_value(
            field_type=field_type,
            field=field,
            value=default_value,
            required=required,
        )
    return normalized

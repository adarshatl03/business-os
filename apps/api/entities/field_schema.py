from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError

from entities.choice_fields import (
    is_boolean_type,
    is_choice_family,
    validate_boolean_field_definition,
    validate_choice_field_definition,
)
from entities.date_fields import is_date_family, validate_date_field_definition
from entities.lookup_fields import is_lookup_family, validate_lookup_field_definition
from entities.numeric_fields import is_numeric_family, validate_numeric_field_definition
from entities.system_fields import is_system_family, validate_system_field_definition
from entities.text_fields import is_text_family, validate_text_field_definition


def validate_field_schema(field) -> dict[str, Any]:  # type: ignore[no-untyped-def]
    field_type = field.field_type
    configuration = field.configuration
    default_value = field.default_value
    required = field.required
    if is_text_family(field_type):
        return validate_text_field_definition(
            field_type=field_type,
            configuration=configuration,
            default_value=default_value,
            required=required,
        )
    if is_numeric_family(field_type):
        return validate_numeric_field_definition(
            field_type=field_type,
            configuration=configuration,
            default_value=default_value,
            required=required,
        )
    if is_date_family(field_type):
        return validate_date_field_definition(
            field_type=field_type,
            configuration=configuration,
            default_value=default_value,
            required=required,
        )
    if is_boolean_type(field_type):
        return validate_boolean_field_definition(
            configuration=configuration,
            default_value=default_value,
            required=required,
        )
    if is_choice_family(field_type):
        return validate_choice_field_definition(
            field_type=field_type,
            field=field,
            configuration=configuration,
            default_value=default_value,
            required=required,
        )
    if is_lookup_family(field_type):
        return validate_lookup_field_definition(
            field=field,
            field_type=field_type,
            configuration=configuration,
            default_value=default_value,
            required=required,
        )
    if is_system_family(field_type):
        return validate_system_field_definition(
            field_type=field_type,
            configuration=configuration,
            default_value=default_value,
            required=required,
            read_only=field.read_only,
            unique=field.unique,
        )
    if field_type == "attachment":
        if configuration not in (None, "", {}):
            raise ValidationError(
                {"configuration": "Attachment configuration waits on the file service."}
            )
        if default_value is not None:
            raise ValidationError({"default_value": "Attachment fields cannot have defaults."})
        return {}
    raise ValidationError({"field_type": "Enter a supported field type."})

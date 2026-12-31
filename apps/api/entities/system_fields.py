from __future__ import annotations

import re
from typing import Any

from django.core.exceptions import ValidationError

SYSTEM_FAMILY = (
    "record_id",
    "created_at",
    "updated_at",
    "created_by",
    "updated_by",
    "auto_number",
    "workflow_status",
)
AUTO_NUMBER_KEYS = {"prefix", "pad"}
_PREFIX = re.compile(r"^[A-Za-z0-9_-]{0,16}$")
MAX_PAD = 12


def is_system_family(field_type: str) -> bool:
    return field_type in SYSTEM_FAMILY


def normalize_system_configuration(field_type: str, configuration: Any) -> dict[str, Any]:
    if not is_system_family(field_type):
        raise ValidationError({"field_type": "System-field validation requires a system type."})
    if configuration in (None, ""):
        configuration = {}
    if not isinstance(configuration, dict):
        raise ValidationError({"configuration": "Configuration must be an object."})
    if field_type != "auto_number":
        if configuration:
            raise ValidationError(
                {"configuration": "This system field does not accept extra configuration keys."}
            )
        return {}
    unknown = sorted(set(configuration) - AUTO_NUMBER_KEYS)
    if unknown:
        raise ValidationError({"configuration": "Auto-number fields only accept prefix and pad."})
    prefix = configuration.get("prefix", "")
    pad = configuration.get("pad", 4)
    if not isinstance(prefix, str) or not _PREFIX.fullmatch(prefix):
        raise ValidationError(
            {"configuration": "prefix must be up to 16 letters, digits, underscores or hyphens."}
        )
    if not isinstance(pad, int) or isinstance(pad, bool) or pad < 0 or pad > MAX_PAD:
        raise ValidationError({"configuration": "pad must be an integer between 0 and 12."})
    return {"prefix": prefix, "pad": pad}


def reject_client_system_value(value: Any) -> None:
    if value is not None:
        raise ValidationError({"value": "System fields are assigned by the server."})


def validate_system_field_definition(
    *,
    field_type: str,
    configuration: Any,
    default_value: Any,
    required: bool,
    read_only: bool,
    unique: bool,
) -> dict[str, Any]:
    normalized = normalize_system_configuration(field_type, configuration)
    if default_value is not None:
        raise ValidationError({"default_value": "System fields cannot have client defaults."})
    if not read_only:
        raise ValidationError({"read_only": "System fields are read-only."})
    if field_type in {"record_id", "auto_number"} and not unique:
        raise ValidationError({"unique": "This system field must be unique."})
    if required and default_value is not None:
        raise ValidationError({"default_value": "System fields cannot have client defaults."})
    return normalized

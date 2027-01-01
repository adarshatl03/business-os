from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.exceptions import ValidationError

from files.validation import ALLOWED_UPLOAD_TYPES

ATTACHMENT_KIND_FILE = "file"
ATTACHMENT_KIND_IMAGE = "image"
ATTACHMENT_KINDS = frozenset({ATTACHMENT_KIND_FILE, ATTACHMENT_KIND_IMAGE})
FILE_CONTENT_TYPES = tuple(dict.fromkeys(ALLOWED_UPLOAD_TYPES.values()))
IMAGE_CONTENT_TYPES = tuple(
    content_type for content_type in FILE_CONTENT_TYPES if content_type.startswith("image/")
)
DEFAULT_MAX_FILES = 5
MAX_FILES_CAP = 20
CONFIGURATION_KEYS = frozenset({"kind", "allowedTypes", "maxFiles", "maxFileBytes"})


def is_attachment_type(field_type: str) -> bool:
    return field_type == "attachment"


def _max_file_bytes_cap() -> int:
    return int(getattr(settings, "MAX_UPLOAD_BYTES", 10_485_760))


def _default_allowed_types(kind: str) -> list[str]:
    if kind == ATTACHMENT_KIND_IMAGE:
        return list(IMAGE_CONTENT_TYPES)
    return list(FILE_CONTENT_TYPES)


def normalize_attachment_configuration(configuration: Any) -> dict[str, Any]:
    if configuration in (None, ""):
        configuration = {}
    if not isinstance(configuration, dict):
        raise ValidationError({"configuration": "Configuration must be an object."})
    unknown = sorted(set(configuration) - CONFIGURATION_KEYS)
    if unknown:
        raise ValidationError(
            {
                "configuration": (
                    "Attachment fields only accept kind, allowedTypes, maxFiles and maxFileBytes."
                )
            }
        )
    kind = configuration.get("kind", ATTACHMENT_KIND_FILE)
    if kind not in ATTACHMENT_KINDS:
        raise ValidationError({"configuration": "Attachment kind must be file or image."})
    allowed = configuration.get("allowedTypes", _default_allowed_types(kind))
    if not isinstance(allowed, list) or not allowed:
        raise ValidationError({"configuration": "allowedTypes must be a non-empty list."})
    permitted = set(_default_allowed_types(kind))
    normalized_types: list[str] = []
    for item in allowed:
        if not isinstance(item, str) or item not in permitted:
            raise ValidationError(
                {"configuration": "allowedTypes must use the permitted file or image types."}
            )
        if item not in normalized_types:
            normalized_types.append(item)
    max_files = configuration.get("maxFiles", DEFAULT_MAX_FILES)
    if not isinstance(max_files, int) or isinstance(max_files, bool):
        raise ValidationError({"configuration": "maxFiles must be an integer."})
    if max_files < 1 or max_files > MAX_FILES_CAP:
        raise ValidationError({"configuration": "maxFiles must be between 1 and 20."})
    max_file_bytes = configuration.get("maxFileBytes", _max_file_bytes_cap())
    if not isinstance(max_file_bytes, int) or isinstance(max_file_bytes, bool):
        raise ValidationError({"configuration": "maxFileBytes must be an integer."})
    if max_file_bytes < 1 or max_file_bytes > _max_file_bytes_cap():
        raise ValidationError(
            {"configuration": "maxFileBytes must be between 1 and MAX_UPLOAD_BYTES."}
        )
    return {
        "kind": kind,
        "allowedTypes": normalized_types,
        "maxFiles": max_files,
        "maxFileBytes": max_file_bytes,
    }


def validate_attachment_field_definition(
    *,
    configuration: Any,
    default_value: Any,
    unique: bool = False,
    searchable: bool = False,
) -> dict[str, Any]:
    if unique:
        raise ValidationError({"unique": "This field type cannot be unique."})
    if searchable:
        raise ValidationError({"searchable": "Attachment fields cannot be searchable."})
    if default_value is not None:
        raise ValidationError({"default_value": "Attachment fields cannot have defaults."})
    return normalize_attachment_configuration(configuration)

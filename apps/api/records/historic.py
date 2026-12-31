"""Historic record interpretation and write pinning against published schemas."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError

from records.canonical import canonical_field_id

READS_DURING_MIGRATION = (
    "Readers observe the last committed published pointer and each record's stored "
    "schema version. Migration execution holds row locks until the new pointer commits."
)


def retain_historical_values(
    *,
    stored: dict[str, Any],
    canonical: dict[str, Any],
    definitions: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Keep values for fields that left the current published snapshot."""

    retained: dict[str, Any] = {}
    if isinstance(stored, dict):
        for raw_key, value in stored.items():
            try:
                field_id = canonical_field_id(raw_key)
            except ValidationError:
                continue
            if field_id not in definitions:
                retained[field_id] = value
    return {**retained, **canonical}

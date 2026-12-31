from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from entities.models import EntityField, EntityVersion
from entities.text_fields import is_text_family
from records.exceptions import RecordUniqueConflict
from records.models import EntityRecord, RecordUniqueValue
from records.validation import load_record_definitions
from tenancy.models import Organization


def canonical_unique_reservation(*, field_type: str, value: Any) -> str | None:
    """Return the reservation key, or None when the value must not reserve."""
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        if value == "" and is_text_family(field_type):
            # Optional blank text is stored, but blank is not a unique text value.
            return None
        return value
    raise ValidationError({"data": "Unique field values must be scalar."})


def _field_for_definition(
    *,
    organization: Organization,
    record: EntityRecord,
    field_id: str,
    definition: dict[str, Any],
) -> EntityField:
    live = definition.get("live")
    if isinstance(live, EntityField):
        return live
    field = EntityField.objects.filter(
        organization=organization,
        entity=record.entity,
        pk=field_id,
    ).first()
    if field is None:
        raise ValidationError({field_id: "Unique fields must exist on the entity."})
    return field


def proposed_unique_reservations(
    *,
    organization: Organization,
    record: EntityRecord,
    schema_version: EntityVersion,
    payload: dict[str, Any],
) -> list[tuple[EntityField, str]]:
    definitions = load_record_definitions(
        organization=organization,
        entity=record.entity,
        schema_version=schema_version,
    )
    proposed: list[tuple[EntityField, str]] = []
    for field_id in sorted(definitions):
        definition = definitions[field_id]
        if not definition.get("unique"):
            continue
        if field_id not in payload:
            continue
        canonical = canonical_unique_reservation(
            field_type=str(definition["type"]),
            value=payload[field_id],
        )
        if canonical is None:
            continue
        proposed.append(
            (
                _field_for_definition(
                    organization=organization,
                    record=record,
                    field_id=field_id,
                    definition=definition,
                ),
                canonical,
            )
        )
    return proposed


def _lock_record_reservations(*, organization: Organization, record: EntityRecord) -> None:
    list(
        RecordUniqueValue.objects.select_for_update()
        .filter(organization=organization, record=record)
        .order_by("field_id", "canonical_value")
    )


def sync_record_unique_values(
    *,
    organization: Organization,
    record: EntityRecord,
    schema_version: EntityVersion,
    payload: dict[str, Any],
) -> None:
    proposed = proposed_unique_reservations(
        organization=organization,
        record=record,
        schema_version=schema_version,
        payload=payload,
    )
    _lock_record_reservations(organization=organization, record=record)
    RecordUniqueValue.objects.filter(organization=organization, record=record).delete()
    for field, canonical in proposed:
        try:
            with transaction.atomic():
                RecordUniqueValue.objects.create(
                    organization=organization,
                    entity=record.entity,
                    field=field,
                    record=record,
                    canonical_value=canonical,
                )
        except (IntegrityError, ValidationError) as exc:
            raise RecordUniqueConflict() from exc


def release_record_unique_values(*, organization: Organization, record: EntityRecord) -> None:
    _lock_record_reservations(organization=organization, record=record)
    RecordUniqueValue.objects.filter(organization=organization, record=record).delete()

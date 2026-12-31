from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from entities.models import EntityField, EntityVersion
from entities.system_fields import normalize_system_configuration
from records.models import EntityRecord, RecordSequence
from records.validation import load_record_definitions
from tenancy.models import Organization


def format_auto_number(*, configuration: dict[str, Any], value: int) -> str:
    normalized = normalize_system_configuration("auto_number", configuration)
    digits = str(value)
    pad = int(normalized["pad"])
    if pad:
        digits = digits.zfill(pad)
    return f"{normalized['prefix']}{digits}"


def _lock_sequence(
    *,
    organization: Organization,
    record: EntityRecord,
    field: EntityField,
) -> RecordSequence:
    try:
        with transaction.atomic():
            sequence, _created = RecordSequence.objects.get_or_create(
                organization=organization,
                entity=record.entity,
                field=field,
                defaults={"next_value": 1},
            )
    except IntegrityError, ValidationError:
        sequence = RecordSequence.objects.get(
            organization=organization,
            entity=record.entity,
            field=field,
        )
    locked = (
        RecordSequence.objects.select_for_update()
        .filter(organization=organization, pk=sequence.pk)
        .first()
    )
    if locked is None:
        raise ValidationError({"data": "Auto-number sequence is unavailable."})
    return locked


def allocate_auto_numbers(
    *,
    organization: Organization,
    record: EntityRecord,
    schema_version: EntityVersion,
) -> dict[str, str]:
    definitions = load_record_definitions(
        organization=organization,
        entity=record.entity,
        schema_version=schema_version,
    )
    allocated: dict[str, str] = {}
    for field_id in sorted(definitions):
        definition = definitions[field_id]
        if definition["type"] != "auto_number":
            continue
        live = definition.get("live")
        if isinstance(live, EntityField):
            field = live
        else:
            field = EntityField.objects.filter(
                organization=organization,
                entity=record.entity,
                pk=field_id,
            ).first()
        if field is None:
            raise ValidationError({field_id: "Auto-number fields must exist on the entity."})
        sequence = _lock_sequence(organization=organization, record=record, field=field)
        value = sequence.next_value
        sequence.next_value = value + 1
        sequence.save()
        configuration = (
            definition["configuration"] if isinstance(definition["configuration"], dict) else {}
        )
        allocated[field_id] = format_auto_number(configuration=configuration, value=value)
    return allocated

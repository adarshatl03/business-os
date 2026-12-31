"""Isolated application draft preview. Never writes live records."""

from __future__ import annotations

from decimal import Decimal
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from applications.models import Application
from entities.choice_fields import MULTI_CHOICE_TYPES, is_choice_family
from entities.models import Entity, EntityField, EntityFieldOption
from entities.numeric_fields import DEFAULT_SCALE, is_numeric_family
from entities.system_fields import is_system_family
from entities.text_fields import is_text_family
from identity.models import User
from policy.field_masks import mask_record_data
from policy.resolution import GrantDecision
from records.services import list_entity_records
from tenancy.models import Membership, Organization

PREVIEW_FORMAT_VERSION = 1
PREVIEW_MODES = ("synthetic", "live")
DEFAULT_PREVIEW_MODE = "synthetic"
LIVE_RECORD_LIMIT = 5
TEXT_SAMPLES = {
    "text": "Sample text",
    "multiline": "Sample text",
    "email": "preview@example.com",
    "url": "https://example.com/preview",
    "phone": "+15555550100",
}


def preview_application_draft(
    *,
    organization: Organization,
    application_id: UUID,
    mode: str = DEFAULT_PREVIEW_MODE,
    actor: User | None = None,
    membership: Membership | None = None,
    decision: GrantDecision | None = None,
) -> dict[str, Any]:
    if mode not in PREVIEW_MODES:
        raise ValidationError({"mode": "Preview mode must be synthetic or live."})
    application = Application.objects.filter(
        organization=organization,
        pk=application_id,
    ).first()
    if application is None:
        raise ValidationError({"application": "Application not found."})
    entities = list(
        Entity.objects.filter(
            organization=organization,
            application=application,
            status=Entity.Status.ACTIVE,
        ).order_by("name", "id")
    )
    preview_entities = [
        _preview_entity(
            organization=organization,
            entity=entity,
            mode=mode,
            actor=actor,
            membership=membership,
            decision=decision,
        )
        for entity in entities
    ]
    return {
        "formatVersion": PREVIEW_FORMAT_VERSION,
        "applicationId": application.id,
        "draftRevision": application.draft_revision,
        "mode": mode,
        "mutatesLiveRecords": False,
        "entities": preview_entities,
    }


def _preview_entity(
    *,
    organization: Organization,
    entity: Entity,
    mode: str,
    actor: User | None,
    membership: Membership | None,
    decision: GrantDecision | None,
) -> dict[str, Any]:
    fields = list(
        EntityField.objects.filter(
            organization=organization,
            entity=entity,
            status__in=(EntityField.Status.ACTIVE, EntityField.Status.DEPRECATED),
        ).order_by("sort_order", "id")
    )
    options_by_field = _options_by_field(organization=organization, fields=fields)
    payload_fields = []
    for field in fields:
        item: dict[str, Any] = {
            "id": field.id,
            "label": field.label,
            "fieldType": field.field_type,
        }
        if mode == "synthetic":
            item["sampleValue"] = _synthetic_sample(field, options_by_field.get(field.id, []))
        payload_fields.append(item)
    records: list[dict[str, Any]] = []
    if mode == "live":
        if actor is None or membership is None or decision is None:
            raise ValidationError({"mode": "Live preview requires authorized record access."})
        _listed_entity, listed = list_entity_records(
            organization=organization,
            actor=actor,
            decision=decision,
            entity_id=entity.id,
        )
        if _listed_entity.application_id != entity.application_id:
            raise ValidationError({"application": "Application not found."})
        for record in listed[:LIVE_RECORD_LIMIT]:
            records.append(
                {
                    "id": record.id,
                    "recordVersion": record.record_version,
                    "data": mask_record_data(membership=membership, data=record.data),
                }
            )
    return {
        "id": entity.id,
        "name": entity.name,
        "alias": entity.alias,
        "fields": payload_fields,
        "records": records,
    }


def _options_by_field(
    *,
    organization: Organization,
    fields: list[EntityField],
) -> dict[UUID, list[EntityFieldOption]]:
    grouped: dict[UUID, list[EntityFieldOption]] = {field.id: [] for field in fields}
    if not fields:
        return grouped
    options = EntityFieldOption.objects.filter(
        organization=organization,
        field_id__in=[field.id for field in fields],
        status=EntityFieldOption.Status.ACTIVE,
    ).order_by("sort_order", "id")
    for option in options:
        grouped.setdefault(option.field_id, []).append(option)
    return grouped


def _synthetic_sample(field: EntityField, options: list[EntityFieldOption]) -> Any:
    field_type = field.field_type
    if is_text_family(field_type):
        return TEXT_SAMPLES[field_type]
    if field_type == "integer":
        return 1
    if is_numeric_family(field_type):
        scale = field.configuration.get("scale", DEFAULT_SCALE)
        if not isinstance(scale, int):
            scale = DEFAULT_SCALE
        return format(Decimal("1").quantize(Decimal("1").scaleb(-scale)), f".{scale}f")
    if field_type == "date":
        return "2026-01-15"
    if field_type == "time":
        return "09:00:00"
    if field_type == "datetime":
        return "2026-01-15T09:00:00Z"
    if field_type == "boolean":
        return False
    if is_choice_family(field_type):
        if not options:
            return [] if field_type in MULTI_CHOICE_TYPES else None
        first = str(options[0].id)
        return [first] if field_type in MULTI_CHOICE_TYPES else first
    if is_system_family(field_type) or field_type in {"user", "lookup", "attachment"}:
        return None
    return None

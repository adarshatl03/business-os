"""Authorized published schema reads, including pinned historical versions."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from entities.models import Entity, EntityField, EntityVersion
from records.historic import READS_DURING_MIGRATION
from tenancy.models import Organization


def get_published_entity_schema(
    *,
    organization: Organization,
    entity_id: UUID,
    schema_version_id: UUID | None = None,
) -> dict[str, Any]:
    entity = (
        Entity.objects.select_related("active_version")
        .filter(
            organization=organization,
            pk=entity_id,
            status=Entity.Status.ACTIVE,
        )
        .first()
    )
    if entity is None:
        raise ValidationError({"entity": "Entity not found."})
    if schema_version_id is None:
        if entity.active_version_id is None:
            raise ValidationError({"schemaVersionId": "Schema version not found."})
        version = entity.active_version
    else:
        version = EntityVersion.objects.filter(
            organization=organization,
            entity=entity,
            pk=schema_version_id,
        ).first()
        if version is None:
            raise ValidationError({"schemaVersionId": "Schema version not found."})
    if version is None:
        raise ValidationError({"schemaVersionId": "Schema version not found."})
    current = entity.active_version_id == version.id
    schema = version.schema if isinstance(version.schema, dict) else {}
    fields = schema.get("fields") if isinstance(schema.get("fields"), list) else []
    payload_fields = [dict(item) for item in fields if isinstance(item, dict)]
    if current:
        payload_fields = _overlay_current_labels(
            organization=organization,
            entity=entity,
            fields=payload_fields,
        )
    return {
        "entityId": str(entity.id),
        "schemaVersionId": str(version.id),
        "current": current,
        "formatVersion": schema.get("formatVersion", 1),
        "fields": payload_fields,
        "readsDuringMigration": READS_DURING_MIGRATION,
    }


def _overlay_current_labels(
    *,
    organization: Organization,
    entity: Entity,
    fields: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    live = {
        str(field.id): field
        for field in EntityField.objects.filter(organization=organization, entity=entity)
    }
    overlaid: list[dict[str, Any]] = []
    for item in fields:
        field_id = str(item.get("id", ""))
        current = live.get(field_id)
        next_item = dict(item)
        if current is not None:
            next_item["label"] = current.label
            next_item["description"] = current.description
        overlaid.append(next_item)
    return overlaid

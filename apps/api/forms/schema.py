"""Validate form definitions against the entity field catalog."""

from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from entities.models import Entity, EntityField
from forms.layout import collect_layout_field_ids, parse_form_definition
from tenancy.models import Organization


def canonical_form_bytes(definition: dict[str, Any]) -> bytes:
    return json.dumps(definition, sort_keys=True, separators=(",", ":")).encode("utf-8")


def form_checksum(definition: dict[str, Any]) -> str:
    digest = hashlib.sha256(canonical_form_bytes(definition)).hexdigest()
    return f"sha256:{digest}"


def validate_form_definition(
    document: Any,
    *,
    organization: Organization,
    entity: Entity,
    form_id: UUID,
) -> dict[str, Any]:
    if entity.organization_id != organization.id:
        raise ValidationError({"entity": "Entity must belong to the same organization."})
    definition = parse_form_definition(document, form_id=form_id, entity_id=entity.id)
    field_ids = collect_layout_field_ids(definition)
    if not field_ids:
        return definition
    configured = {
        str(field_id)
        for field_id in EntityField.objects.filter(
            organization=organization,
            entity=entity,
            pk__in=field_ids,
        )
        .exclude(status=EntityField.Status.ARCHIVED)
        .values_list("id", flat=True)
    }
    if configured != set(field_ids):
        raise ValidationError(
            {"layout": "Form field IDs must match configured fields."},
        )
    return definition

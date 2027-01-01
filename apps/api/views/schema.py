"""Validate view definitions against entity fields and forms."""

from __future__ import annotations

import hashlib
import json
from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from entities.models import Entity, EntityField, EntityFieldOption
from forms.layout import parse_form_definition
from forms.models import Form
from records.query_request import validate_query_request
from tenancy.models import Organization
from views.definition import collect_view_field_ids, collect_view_form_ids, parse_view_definition


def canonical_view_bytes(definition: dict[str, Any]) -> bytes:
    return json.dumps(definition, sort_keys=True, separators=(",", ":")).encode("utf-8")


def view_checksum(definition: dict[str, Any]) -> str:
    digest = hashlib.sha256(canonical_view_bytes(definition)).hexdigest()
    return f"sha256:{digest}"


def validate_view_definition(
    document: Any,
    *,
    organization: Organization,
    entity: Entity,
    view_id: UUID,
) -> dict[str, Any]:
    if entity.organization_id != organization.id:
        raise ValidationError({"entity": "Entity must belong to the same organization."})
    definition = parse_view_definition(document, view_id=view_id, entity_id=entity.id)
    fields = _query_fields(organization=organization, entity=entity)
    configured = {field["id"] for field in fields}
    field_ids = collect_view_field_ids(definition)
    if any(field_id not in configured for field_id in field_ids):
        raise ValidationError({"columns": "View field IDs must match configured fields."})
    try:
        validate_query_request(
            {"filter": definition["filter"], "sort": definition["sort"]},
            fields=fields,
        )
    except ValidationError as exc:
        raise ValidationError({"filter": "View filters and sort must match field types."}) from exc
    form_ids = collect_view_form_ids(definition)
    forms = {
        str(form.id): form
        for form in Form.objects.filter(
            organization=organization,
            entity=entity,
            status=Form.Status.ACTIVE,
            pk__in=form_ids,
        )
    }
    if set(forms) != set(form_ids):
        raise ValidationError({"forms": "View forms must be active forms on this entity."})
    for mode, form_id in definition["forms"].items():
        if form_id is None:
            continue
        parsed = parse_form_definition(
            forms[form_id].draft_definition,
            form_id=forms[form_id].id,
            entity_id=entity.id,
        )
        if mode not in parsed["modes"]:
            raise ValidationError({"forms": "View forms must support the bound action."})
    return definition


def _query_fields(*, organization: Organization, entity: Entity) -> list[dict[str, Any]]:
    fields: list[dict[str, Any]] = []
    for field in EntityField.objects.filter(organization=organization, entity=entity).exclude(
        status=EntityField.Status.ARCHIVED
    ):
        option_ids = [
            str(option_id)
            for option_id in EntityFieldOption.objects.filter(
                organization=organization,
                field=field,
            ).values_list("id", flat=True)
        ]
        fields.append(
            {
                "id": str(field.id),
                "type": field.field_type,
                "status": field.status,
                "configuration": field.configuration,
                "optionIds": option_ids,
            }
        )
    return fields

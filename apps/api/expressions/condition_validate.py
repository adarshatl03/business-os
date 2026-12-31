"""Authoritative backend validation for versioned condition documents."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from entities.models import Entity, EntityField
from expressions.condition_ast import evaluate_condition_ast, parse_condition_document
from policy.field_masks import mask_record_data, readable_field_ids
from records.canonical import canonical_field_id
from tenancy.models import Membership, Organization

SAFE_FIELD_ERROR = "Condition field IDs must match configured fields."


def validate_condition_document(
    document: Any,
    *,
    organization: Organization,
    membership: Membership,
    entity: Entity,
) -> dict[str, Any]:
    fields = _active_fields(organization=organization, entity=entity)
    parsed = parse_condition_document(document, fields=fields)
    referenced = _referenced_field_ids(parsed["expression"])
    readable = readable_field_ids(
        membership=membership,
        field_ids=[UUID(field["id"]) for field in fields],
    )
    if any(field_id not in readable for field_id in referenced):
        raise ValidationError({"expression": SAFE_FIELD_ERROR})
    if membership.organization_id != organization.id or entity.organization_id != organization.id:
        raise ValidationError({"expression": SAFE_FIELD_ERROR})
    return parsed


def evaluate_authorized_condition(
    document: Any,
    *,
    organization: Organization,
    membership: Membership,
    entity: Entity,
    payload: Any,
) -> bool:
    parsed = validate_condition_document(
        document,
        organization=organization,
        membership=membership,
        entity=entity,
    )
    fields = _active_fields(organization=organization, entity=entity)
    readable = readable_field_ids(
        membership=membership,
        field_ids=[UUID(field["id"]) for field in fields],
    )
    masked = mask_record_data(membership=membership, data=payload, readable=readable)
    return evaluate_condition_ast(parsed["expression"], payload=masked, fields=fields)


def _active_fields(*, organization: Organization, entity: Entity) -> list[dict[str, Any]]:
    fields: list[dict[str, Any]] = []
    for field in EntityField.objects.filter(organization=organization, entity=entity).exclude(
        status=EntityField.Status.ARCHIVED
    ):
        fields.append(
            {
                "id": str(field.id),
                "type": field.field_type,
                "configuration": field.configuration,
            }
        )
    return fields


def _referenced_field_ids(node: dict[str, Any]) -> set[str]:
    referenced: set[str] = set()
    if "left" in node and isinstance(node["left"], dict) and "fieldId" in node["left"]:
        referenced.add(canonical_field_id(node["left"]["fieldId"]))
    right = node.get("right")
    if isinstance(right, dict) and "fieldId" in right:
        referenced.add(canonical_field_id(right["fieldId"]))
    for child in node.get("args") or []:
        if isinstance(child, dict):
            referenced.update(_referenced_field_ids(child))
    return referenced

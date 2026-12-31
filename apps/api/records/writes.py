from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError

from entities.date_fields import canonical_datetime
from entities.field_rules import (
    ConditionEvalBudget,
    assert_definition_rule_graph,
    default_for_field,
    field_catalog,
    field_is_visible,
)
from entities.models import Entity, EntityVersion
from entities.system_fields import is_system_family
from identity.models import User
from records.canonical import canonical_field_id
from records.models import EntityRecord
from records.validation import load_record_definitions
from tenancy.models import Organization

_ASSIGNED_SYSTEM_TYPES = frozenset(
    {"record_id", "created_at", "updated_at", "created_by", "updated_by"}
)


def apply_create_defaults(
    *,
    organization: Organization,
    entity: Entity,
    schema_version: EntityVersion,
    payload: Any,
) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValidationError({"data": "Record data must be an object."})
    definitions = load_record_definitions(
        organization=organization,
        entity=entity,
        schema_version=schema_version,
    )
    working: dict[str, Any] = {}
    extras: dict[str, Any] = {}
    present: set[str] = set()
    can_canonicalize = True
    for raw_key, value in payload.items():
        try:
            field_id = canonical_field_id(raw_key)
        except ValidationError:
            extras[str(raw_key)] = value
            can_canonicalize = False
            continue
        if field_id in present:
            can_canonicalize = False
        present.add(field_id)
        working[field_id] = value
    merged = dict(payload) if not can_canonicalize else {**working, **extras}
    eval_payload = dict(payload) if not can_canonicalize else working
    catalog = field_catalog(definitions)
    assert_definition_rule_graph(definitions)
    budget = ConditionEvalBudget()
    for _ in range(len(definitions) + 1):
        applied = False
        for field_id, definition in definitions.items():
            if field_id in present or field_id in merged:
                continue
            if definition["readOnly"] or is_system_family(definition["type"]):
                continue
            if definition["type"] == "attachment":
                continue
            if not field_is_visible(
                definition,
                payload=eval_payload,
                catalog=catalog,
                budget=budget,
            ):
                continue
            default_value = default_for_field(
                definition,
                payload=eval_payload,
                catalog=catalog,
                budget=budget,
            )
            if default_value is None:
                continue
            merged[field_id] = default_value
            eval_payload[field_id] = default_value
            applied = True
        if not applied:
            break
    return merged


def merge_record_patch(
    *,
    stored: dict[str, Any],
    changes: Any,
    unset_field_ids: list[Any] | None,
    definitions: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    if not isinstance(stored, dict):
        raise ValidationError({"data": "Record data must be an object."})
    if not isinstance(changes, dict):
        raise ValidationError({"changes": "Record changes must be an object."})
    unset_ids = [] if unset_field_ids is None else unset_field_ids
    if not isinstance(unset_ids, list):
        raise ValidationError({"unsetFieldIds": "unsetFieldIds must be a list of field IDs."})

    merged = {
        field_id: value
        for field_id, value in stored.items()
        if field_id in definitions
        and not definitions[field_id]["readOnly"]
        and not is_system_family(definitions[field_id]["type"])
        and definitions[field_id]["type"] != "attachment"
    }
    changed: set[str] = set()
    for raw_key, value in changes.items():
        field_id = canonical_field_id(raw_key)
        if field_id in changed:
            raise ValidationError(
                {"changes": "Record keys must be unique after UUID normalization."}
            )
        changed.add(field_id)
        merged[field_id] = value

    unset: set[str] = set()
    for raw_id in unset_ids:
        if not isinstance(raw_id, str):
            raise ValidationError({"unsetFieldIds": "unsetFieldIds must be field UUID strings."})
        field_id = canonical_field_id(raw_id)
        if field_id in unset:
            raise ValidationError({"unsetFieldIds": "unsetFieldIds cannot repeat field IDs."})
        if field_id in changed:
            raise ValidationError(
                {"unsetFieldIds": "A field cannot be changed and unset in the same request."}
            )
        definition = definitions.get(field_id)
        if definition is None:
            raise ValidationError({field_id: "Unknown or archived fields cannot be written."})
        if definition["readOnly"] or is_system_family(definition["type"]):
            raise ValidationError({field_id: "This field is read-only."})
        if definition["required"]:
            raise ValidationError({field_id: "Required fields cannot be unset."})
        unset.add(field_id)
        merged.pop(field_id, None)
    return merged


def writable_payload(
    payload: dict[str, Any], definitions: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    return {
        field_id: value
        for field_id, value in payload.items()
        if field_id in definitions
        and not definitions[field_id]["readOnly"]
        and not is_system_family(definitions[field_id]["type"])
        and definitions[field_id]["type"] != "attachment"
    }


def assign_system_fields(
    *,
    payload: dict[str, Any],
    record: EntityRecord,
    actor: User,
    definitions: dict[str, dict[str, Any]],
    creating: bool,
    stored: dict[str, Any] | None = None,
) -> dict[str, Any]:
    assigned = dict(payload)
    previous = stored if isinstance(stored, dict) else {}
    for field_id, definition in definitions.items():
        field_type = definition["type"]
        if field_type == "auto_number":
            if field_id in assigned and isinstance(assigned[field_id], str):
                continue
            if not creating and isinstance(previous.get(field_id), str):
                assigned[field_id] = previous[field_id]
            continue
        if field_type not in _ASSIGNED_SYSTEM_TYPES:
            continue
        if field_type == "record_id":
            assigned[field_id] = str(record.id)
        elif field_type == "created_at":
            if creating or field_id not in assigned:
                assigned[field_id] = canonical_datetime(record.created_at)
        elif field_type == "updated_at":
            assigned[field_id] = canonical_datetime(record.updated_at)
        elif field_type == "created_by":
            if creating or field_id not in assigned:
                assigned[field_id] = str(record.created_by_id or actor.id)
        elif field_type == "updated_by":
            assigned[field_id] = str(actor.id)
    return assigned

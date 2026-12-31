from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from entities.choice_fields import (
    is_boolean_type,
    is_choice_family,
    normalize_empty_configuration,
    validate_boolean_value,
    validate_choice_value,
)
from entities.date_fields import (
    is_date_family,
    normalize_date_configuration,
    validate_date_family_value,
)
from entities.field_rules import (
    ConditionEvalBudget,
    apply_field_rules,
    assert_definition_rule_graph,
    field_catalog,
    field_is_visible,
    hidden_field_changed,
)
from entities.lookup_fields import (
    canonical_lookup_id,
    is_lookup_family,
    normalize_lookup_configuration,
    validate_user_lookup_value,
)
from entities.models import Entity, EntityField, EntityVersion
from entities.numeric_fields import (
    is_numeric_family,
    normalize_numeric_configuration,
    validate_numeric_value,
)
from entities.system_fields import is_system_family
from entities.text_fields import (
    is_text_family,
    normalize_text_configuration,
    validate_text_value,
)
from records.canonical import canonical_field_id
from records.models import EntityRecord
from tenancy.models import Organization

_WRITABLE_STATUSES = (EntityField.Status.ACTIVE, EntityField.Status.DEPRECATED)


def _error_message(exc: ValidationError) -> str:
    if hasattr(exc, "message_dict"):
        for messages in exc.message_dict.values():
            if isinstance(messages, list) and messages:
                return str(messages[0])
            if messages:
                return str(messages)
    if exc.messages:
        return str(exc.messages[0])
    return "This field value is invalid."


def _normalize_configuration(
    *,
    field_type: str,
    configuration: Any,
    live: EntityField | None,
) -> dict[str, Any]:
    if is_text_family(field_type):
        return normalize_text_configuration(field_type, configuration)
    if is_numeric_family(field_type):
        return normalize_numeric_configuration(field_type, configuration)
    if is_date_family(field_type):
        return normalize_date_configuration(field_type, configuration)
    if is_boolean_type(field_type) or is_choice_family(field_type):
        return normalize_empty_configuration(configuration, field_type=field_type)
    if is_lookup_family(field_type):
        return normalize_lookup_configuration(live, field_type, configuration)
    if configuration in (None, ""):
        return {}
    if not isinstance(configuration, dict):
        raise ValidationError({"configuration": "Configuration must be an object."})
    return configuration


def _snapshot_fields(schema_version: EntityVersion | None) -> list[dict[str, Any]] | None:
    if schema_version is None:
        return None
    schema = schema_version.schema
    if not isinstance(schema, dict):
        return None
    fields = schema.get("fields")
    if not isinstance(fields, list) or not fields:
        return None
    return fields


def _live_fields(*, organization: Organization, entity: Entity) -> list[EntityField]:
    return list(
        EntityField.objects.filter(
            organization=organization,
            entity=entity,
        ).order_by("sort_order", "id")
    )


def _field_from_snapshot(
    snapshot: dict[str, Any],
    live_by_id: dict[str, EntityField],
) -> dict[str, Any]:
    field_id = canonical_field_id(str(snapshot.get("id", "")))
    live = live_by_id.get(field_id)
    field_type = snapshot.get("type") or snapshot.get("fieldType")
    if not field_type and live is not None:
        field_type = live.field_type
    configuration = snapshot.get("configuration")
    if not isinstance(configuration, dict) and live is not None:
        configuration = live.configuration
    return {
        "id": field_id,
        "type": field_type or "",
        "configuration": _normalize_configuration(
            field_type=str(field_type or ""),
            configuration={} if configuration is None else configuration,
            live=live,
        ),
        "required": bool(snapshot.get("required", live.required if live else False)),
        "readOnly": bool(
            snapshot.get("readOnly", snapshot.get("read_only", live.read_only if live else False))
        ),
        "unique": bool(snapshot.get("unique", live.unique if live else False)),
        "status": snapshot.get("status", live.status if live else EntityField.Status.ACTIVE),
        "validation": list(live.validation) if live is not None else [],
        "live": live,
    }


def load_record_definitions(
    *,
    organization: Organization,
    entity: Entity,
    schema_version: EntityVersion | None,
) -> dict[str, dict[str, Any]]:
    live_fields = _live_fields(organization=organization, entity=entity)
    live_by_id = {str(field.id): field for field in live_fields}
    snapshot = _snapshot_fields(schema_version)
    definitions: dict[str, dict[str, Any]] = {}
    if snapshot is not None:
        for item in snapshot:
            if not isinstance(item, dict) or "id" not in item:
                raise ValidationError({"data": "Schema fields must include immutable field IDs."})
            definition = _field_from_snapshot(item, live_by_id)
            definitions[definition["id"]] = definition
        return definitions
    for field in live_fields:
        definitions[str(field.id)] = {
            "id": str(field.id),
            "type": field.field_type,
            "configuration": _normalize_configuration(
                field_type=field.field_type,
                configuration=field.configuration,
                live=field,
            ),
            "required": field.required,
            "readOnly": field.read_only,
            "unique": field.unique,
            "status": field.status,
            "validation": list(field.validation),
            "live": field,
        }
    return definitions


def _is_blank(field_type: str, value: Any) -> bool:
    if value is None:
        return True
    if is_text_family(field_type) and value == "":
        return True
    if field_type in {"checkbox_group", "multi_select"} and value == []:
        return True
    return False


def _validate_record_lookup(
    *,
    organization: Organization,
    configuration: dict[str, Any],
    value: Any,
    required: bool,
) -> str | None:
    if value is None:
        if required:
            raise ValidationError({"value": "This field is required."})
        return None
    lookup_id = canonical_lookup_id(value)
    target_entity_id = configuration.get("targetEntityId")
    if not isinstance(target_entity_id, str):
        raise ValidationError({"value": "Lookup fields need a target entity."})
    target = EntityRecord.objects.filter(
        organization=organization,
        entity_id=UUID(target_entity_id),
        pk=lookup_id,
        deleted_at__isnull=True,
    ).first()
    if target is None:
        raise ValidationError({"value": "Lookup values must reference an active target record."})
    return lookup_id


def _canonicalize_writable_value(
    *,
    organization: Organization,
    definition: dict[str, Any],
    value: Any,
    previous_value: Any = None,
) -> Any:
    field_type = definition["type"]
    configuration = (
        definition["configuration"] if isinstance(definition["configuration"], dict) else {}
    )
    required = bool(definition["required"])
    live = definition.get("live")
    if value is None:
        if required:
            raise ValidationError({"value": "This field is required."})
        return None
    if is_text_family(field_type):
        return validate_text_value(
            field_type=field_type,
            configuration=configuration,
            value=value,
            required=required,
        )
    if is_numeric_family(field_type):
        return validate_numeric_value(
            field_type=field_type,
            configuration=configuration,
            value=value,
            required=required,
        )
    if is_date_family(field_type):
        return validate_date_family_value(
            field_type=field_type,
            configuration=configuration,
            value=value,
            required=required,
        )
    if is_boolean_type(field_type):
        return validate_boolean_value(value=value, required=required)
    if is_choice_family(field_type):
        return validate_choice_value(
            field_type=field_type,
            field=live,
            value=value,
            required=required,
            previous=previous_value,
        )
    if field_type == "user":
        if live is None:
            raise ValidationError({"value": "User lookup fields must exist on the entity."})
        return validate_user_lookup_value(field=live, value=value, required=required)
    if field_type == "lookup":
        return _validate_record_lookup(
            organization=organization,
            configuration=configuration,
            value=value,
            required=required,
        )
    if is_system_family(field_type) or definition["readOnly"]:
        raise ValidationError({"value": "This field is read-only."})
    if field_type == "attachment":
        raise ValidationError({"value": "Attachment values wait on the file service."})
    raise ValidationError({"value": "Enter a supported field type."})


def validate_record_write(
    *,
    organization: Organization,
    entity: Entity,
    payload: Any,
    schema_version: EntityVersion | None = None,
    partial: bool = False,
    stored: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if entity.organization_id != organization.id:
        raise ValidationError({"entity": "Entity must belong to the same organization."})
    if schema_version is not None and (
        schema_version.organization_id != organization.id or schema_version.entity_id != entity.id
    ):
        raise ValidationError({"schema_version": "Schema version must belong to the same entity."})
    if not isinstance(payload, dict):
        raise ValidationError({"data": "Record data must be an object."})

    definitions = load_record_definitions(
        organization=organization,
        entity=entity,
        schema_version=schema_version,
    )
    errors: dict[str, str] = {}
    canonical: dict[str, Any] = {}
    seen: set[str] = set()
    previous = stored or {}

    for raw_key, value in payload.items():
        try:
            field_id = canonical_field_id(raw_key)
        except ValidationError:
            errors[str(raw_key)] = "Record keys must be field UUID strings."
            continue
        if field_id in seen:
            errors[field_id] = "Record keys must be unique after UUID normalization."
            continue
        seen.add(field_id)
        definition = definitions.get(field_id)
        if definition is None or definition["status"] not in _WRITABLE_STATUSES:
            errors[field_id] = "Unknown or archived fields cannot be written."
            continue
        if definition["readOnly"] or is_system_family(definition["type"]):
            errors[field_id] = "This field is read-only."
            continue
        if definition["type"] == "attachment":
            errors[field_id] = "Attachment values wait on the file service."
            continue
        try:
            canonical[field_id] = _canonicalize_writable_value(
                organization=organization,
                definition=definition,
                value=value,
                previous_value=previous.get(field_id),
            )
        except ValidationError as exc:
            errors[field_id] = _error_message(exc)

    catalog = field_catalog(definitions)
    assert_definition_rule_graph(definitions)
    budget = ConditionEvalBudget()
    if not partial:
        for field_id, definition in definitions.items():
            if definition["status"] not in _WRITABLE_STATUSES:
                continue
            if definition["readOnly"] or is_system_family(definition["type"]):
                continue
            if definition["type"] == "attachment":
                continue
            visible = field_is_visible(
                definition,
                payload=canonical,
                catalog=catalog,
                budget=budget,
            )
            if not visible:
                if hidden_field_changed(field_id, payload=canonical, previous=previous):
                    errors.setdefault(
                        field_id,
                        "Hidden field values are retained and cannot be changed.",
                    )
                elif field_id in previous:
                    canonical[field_id] = previous[field_id]
                else:
                    canonical.pop(field_id, None)
                continue
            if not definition["required"]:
                continue
            if field_id not in canonical or _is_blank(definition["type"], canonical.get(field_id)):
                errors.setdefault(field_id, "This field is required.")

    if not errors:
        errors.update(
            apply_field_rules(
                definitions=definitions,
                payload=canonical,
                stored=stored,
                budget=budget,
            )
        )

    if errors:
        raise ValidationError(errors)
    return canonical

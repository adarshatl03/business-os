"""Published and draft form runtime projection with field masks and defaults."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from applications.models import Application
from entities.field_rules import (
    ConditionEvalBudget,
    assert_definition_rule_graph,
    assert_field_rule_graph,
    condition_field_ids,
    field_catalog,
    field_is_visible,
)
from entities.models import Entity, EntityField, EntityFieldOption, EntityVersion
from entities.system_fields import is_system_family
from expressions.condition_ast import evaluate_condition_document
from forms.layout import FORM_MODES, collect_layout_field_ids, parse_form_definition
from forms.models import Form
from forms.selection import parse_form_selection, resolve_selected_form_id
from identity.models import User
from policy.field_masks import mask_record_data, readable_field_ids, writable_field_ids
from policy.resolution import GrantDecision
from records.query_lookups import resolve_record_lookup, resolve_user_lookup
from records.services import get_entity_record
from records.validation import load_record_definitions
from tenancy.models import Membership, Organization

CREATE_DENIED = "This application is not accepting record writes."
RUNTIME_RULE_KINDS = frozenset({"visibleWhen", "requiredWhen", "readOnlyWhen", "constraint"})


def _require_mode(mode: str | None) -> str:
    if mode not in FORM_MODES:
        raise ValidationError({"mode": "Enter a supported form mode."})
    return mode


def _active_entity(*, organization: Organization, entity_id: UUID) -> Entity:
    entity = (
        Entity.objects.select_related("application", "active_version")
        .filter(
            organization=organization,
            pk=entity_id,
            status=Entity.Status.ACTIVE,
        )
        .first()
    )
    if entity is None:
        raise ValidationError({"entity": "Entity not found."})
    return entity


def _active_form(
    *,
    organization: Organization,
    entity: Entity,
    form_id: UUID,
    application_id: UUID | None = None,
) -> Form:
    query = Form.objects.filter(
        organization=organization,
        entity=entity,
        pk=form_id,
        status=Form.Status.ACTIVE,
    )
    if application_id is not None:
        query = query.filter(application_id=application_id)
    form = query.first()
    if form is None:
        raise ValidationError({"form": "Form not found."})
    return form


def _option_payload(options: Any) -> list[dict[str, str]]:
    if not isinstance(options, list):
        return []
    payload: list[dict[str, str]] = []
    for item in options:
        if not isinstance(item, dict) or "id" not in item:
            continue
        payload.append({"id": str(item["id"]), "label": str(item.get("label", ""))})
    return payload


def _live_options(*, organization: Organization, field: EntityField) -> list[dict[str, str]]:
    return [
        {"id": str(option.id), "label": option.label}
        for option in EntityFieldOption.objects.filter(
            organization=organization,
            field=field,
        ).order_by("sort_order", "id")
    ]


def _overlay_labels(
    *,
    organization: Organization,
    entity: Entity,
    fields: dict[str, dict[str, Any]],
) -> None:
    live = {
        str(field.id): field
        for field in EntityField.objects.filter(organization=organization, entity=entity)
    }
    for field_id, item in fields.items():
        current = live.get(field_id)
        if current is not None:
            item["label"] = current.label


def _draft_field_map(
    *,
    organization: Organization,
    entity: Entity,
) -> dict[str, dict[str, Any]]:
    fields: dict[str, dict[str, Any]] = {}
    for field in EntityField.objects.filter(organization=organization, entity=entity).exclude(
        status=EntityField.Status.ARCHIVED
    ):
        fields[str(field.id)] = {
            "id": str(field.id),
            "label": field.label,
            "fieldType": field.field_type,
            "required": field.required,
            "readOnly": field.read_only,
            "default": field.default_value,
            "validation": list(field.validation or []),
            "configuration": field.configuration or {},
            "options": _live_options(organization=organization, field=field),
            "live": field,
        }
    return fields


def _published_field_map(
    *,
    organization: Organization,
    entity: Entity,
    schema_version: EntityVersion,
) -> dict[str, dict[str, Any]]:
    schema = schema_version.schema if isinstance(schema_version.schema, dict) else {}
    raw_fields = schema.get("fields") if isinstance(schema.get("fields"), list) else []
    fields: dict[str, dict[str, Any]] = {}
    for item in raw_fields:
        if not isinstance(item, dict) or "id" not in item:
            continue
        field_id = str(item["id"])
        fields[field_id] = {
            "id": field_id,
            "label": str(item.get("label", "")),
            "fieldType": str(item.get("fieldType") or item.get("type") or ""),
            "required": bool(item.get("required", False)),
            "readOnly": bool(item.get("readOnly", False)),
            "default": item.get("default"),
            "validation": list(item.get("validation") or []),
            "configuration": item.get("configuration")
            if isinstance(item.get("configuration"), dict)
            else {},
            "options": _option_payload(item.get("options")),
        }
    if entity.active_version_id == schema_version.id:
        _overlay_labels(organization=organization, entity=entity, fields=fields)
    return fields


def _runtime_default(
    definition: dict[str, Any],
    *,
    payload: dict[str, Any],
    catalog: list[dict[str, Any]],
    budget: ConditionEvalBudget,
) -> Any:
    rules = definition.get("validation") or []
    for rule in rules:
        if not isinstance(rule, dict) or rule.get("kind") != "defaultWhen":
            continue
        budget.consume()
        if evaluate_condition_document(
            rule.get("condition"),
            payload=payload,
            fields=catalog,
        ):
            return rule.get("value")
    return definition.get("default")


def _create_defaults(
    *,
    organization: Organization,
    entity: Entity,
    schema_version: EntityVersion | None,
    field_map: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    definitions = load_record_definitions(
        organization=organization,
        entity=entity,
        schema_version=schema_version,
    )
    for field_id, item in field_map.items():
        if field_id in definitions:
            definitions[field_id]["validation"] = item.get("validation") or []
            definitions[field_id]["default"] = item.get("default")
    catalog = field_catalog(definitions)
    assert_definition_rule_graph(definitions)
    budget = ConditionEvalBudget()
    merged: dict[str, Any] = {}
    for _ in range(len(definitions) + 1):
        applied = False
        for field_id, definition in definitions.items():
            if field_id in merged:
                continue
            if definition["readOnly"] or is_system_family(definition["type"]):
                continue
            if definition["type"] == "attachment":
                continue
            if not field_is_visible(
                definition,
                payload=merged,
                catalog=catalog,
                budget=budget,
            ):
                continue
            default_value = _runtime_default(
                {**definition, "default": field_map.get(field_id, {}).get("default")},
                payload=merged,
                catalog=catalog,
                budget=budget,
            )
            if default_value is None:
                continue
            merged[field_id] = default_value
            applied = True
        if not applied:
            break
    return merged


def _filter_layout(nodes: list[dict[str, Any]], visible: set[str]) -> list[dict[str, Any]]:
    filtered: list[dict[str, Any]] = []
    for node in nodes:
        if node["kind"] == "field":
            if node["fieldId"] in visible:
                filtered.append(node)
            continue
        children = _filter_layout(node.get("children") or [], visible)
        next_node = dict(node)
        next_node["children"] = children
        filtered.append(next_node)
    return filtered


def _field_read_only(
    *,
    mode: str,
    field: dict[str, Any],
    writable: bool,
    fail_closed_readonly: bool = False,
) -> bool:
    if mode == "view":
        return True
    if (
        field["readOnly"]
        or fail_closed_readonly
        or is_system_family(field["fieldType"])
        or field["fieldType"] == "attachment"
    ):
        return True
    return not writable


def _sanitize_runtime_rules(
    rules: Any,
    *,
    readable: set[str] | None,
) -> tuple[list[dict[str, Any]], bool, bool]:
    if not isinstance(rules, list):
        return [], False, False
    sanitized: list[dict[str, Any]] = []
    hide_field = False
    lock_field = False
    for rule in rules:
        if not isinstance(rule, dict) or rule.get("kind") not in RUNTIME_RULE_KINDS:
            continue
        referenced = condition_field_ids(rule.get("condition"))
        if readable is not None and any(field_id not in readable for field_id in referenced):
            if rule.get("kind") == "visibleWhen":
                hide_field = True
            elif rule.get("kind") == "readOnlyWhen":
                lock_field = True
            continue
        item = {"kind": rule["kind"], "condition": rule.get("condition")}
        if rule.get("kind") == "constraint":
            item["message"] = rule.get("message")
        sanitized.append(item)
    return sanitized, hide_field, lock_field


def _runtime_configuration(field: dict[str, Any]) -> dict[str, Any]:
    if field["fieldType"] != "lookup":
        return {}
    raw_configuration = field.get("configuration")
    configuration = raw_configuration if isinstance(raw_configuration, dict) else {}
    target = configuration.get("targetEntityId")
    if isinstance(target, str) and target:
        return {"targetEntityId": target}
    return {}


def _runtime_lookups(
    *,
    organization: Organization,
    membership: Membership | None,
    actor: User | None,
    fields: list[dict[str, Any]],
    values: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    if membership is None or actor is None:
        return {}
    displays: dict[str, dict[str, Any]] = {}
    for field in fields:
        field_id = field["id"]
        raw_value = values.get(field_id)
        if field["fieldType"] not in {"lookup", "user"}:
            continue
        if not isinstance(raw_value, str) or not raw_value:
            continue
        try:
            target_id = UUID(raw_value)
        except ValueError:
            displays[field_id] = {"id": raw_value, "label": None, "missing": True}
            continue
        if field["fieldType"] == "user":
            displays[field_id] = resolve_user_lookup(
                organization=organization,
                user_id=target_id,
            )
            continue
        displays[field_id] = resolve_record_lookup(
            organization=organization,
            actor=actor,
            membership=membership,
            record_id=target_id,
        )
    return displays


def _project_runtime(
    *,
    form: Form,
    definition: dict[str, Any],
    field_map: dict[str, dict[str, Any]],
    mode: str,
    source: str,
    form_version_id: UUID | None,
    schema_version_id: UUID | None,
    values: dict[str, Any],
    readable: set[str] | None,
    writable: set[str] | None,
    record_id: UUID | None,
    record_version: int | None,
    organization: Organization,
    membership: Membership | None = None,
    actor: User | None = None,
) -> dict[str, Any]:
    assert_field_rule_graph(
        {field_id: field_map[field_id].get("validation") or [] for field_id in field_map}
    )
    visible_fields: list[dict[str, Any]] = []
    visible_ids: set[str] = set()
    for field_id in collect_layout_field_ids(definition):
        field = field_map.get(field_id)
        if field is None:
            continue
        if readable is not None and field_id not in readable:
            continue
        rules, hide_field, lock_field = _sanitize_runtime_rules(
            field.get("validation"),
            readable=readable,
        )
        if hide_field:
            continue
        can_write = True if writable is None else field_id in writable
        read_only = _field_read_only(
            mode=mode,
            field=field,
            writable=can_write,
            fail_closed_readonly=lock_field,
        )
        visible_ids.add(field_id)
        visible_fields.append(
            {
                "id": field_id,
                "label": field["label"],
                "fieldType": field["fieldType"],
                "required": field["required"],
                "readOnly": read_only,
                "access": "write" if can_write and not read_only else "read",
                "options": field.get("options") or [],
                "validation": rules,
                "configuration": _runtime_configuration(field),
            }
        )
    visible_values = {field_id: values[field_id] for field_id in visible_ids if field_id in values}
    return {
        "formId": form.id,
        "entityId": form.entity_id,
        "applicationId": form.application_id,
        "formVersionId": form_version_id,
        "schemaVersionId": schema_version_id,
        "source": source,
        "mode": mode,
        "modes": list(definition["modes"]),
        "name": definition["name"],
        "layout": _filter_layout(definition["layout"], visible_ids),
        "fields": visible_fields,
        "values": visible_values,
        "lookups": _runtime_lookups(
            organization=organization,
            membership=membership,
            actor=actor,
            fields=visible_fields,
            values=visible_values,
        ),
        "recordId": record_id,
        "recordVersion": record_version,
    }


def _published_selection(*, application: Application, entity_id: UUID) -> dict[str, Any]:
    version = application.active_version
    raw_manifest = version.manifest if version is not None else None
    manifest = raw_manifest if isinstance(raw_manifest, dict) else {}
    entries = manifest.get("formSelections")
    if not isinstance(entries, list):
        return parse_form_selection({})
    for entry in entries:
        if isinstance(entry, dict) and str(entry.get("entityId")) == str(entity_id):
            return parse_form_selection(
                {
                    "formatVersion": 1,
                    "actions": entry.get("actions"),
                    "views": entry.get("views"),
                }
            )
    return parse_form_selection({})


def get_draft_form_selection(
    *,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
) -> dict[str, Any]:
    application = Application.objects.filter(
        organization=organization,
        pk=application_id,
    ).first()
    if application is None:
        raise ValidationError({"application": "Application not found."})
    entity = _active_entity(organization=organization, entity_id=entity_id)
    if entity.application_id != application.id:
        raise ValidationError({"entity": "Entity not found."})
    return parse_form_selection(entity.draft_form_selection)


def get_published_form_selection(
    *,
    organization: Organization,
    entity_id: UUID,
) -> tuple[Entity, dict[str, Any]]:
    entity = _active_entity(organization=organization, entity_id=entity_id)
    application = entity.application
    if application.active_version_id is None:
        raise ValidationError({"form": "Form not found."})
    return entity, _published_selection(application=application, entity_id=entity.id)


def get_draft_selected_form_runtime(
    *,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    mode: str | None,
    view_id: UUID | None = None,
) -> dict[str, Any]:
    selection = get_draft_form_selection(
        organization=organization,
        application_id=application_id,
        entity_id=entity_id,
    )
    form_id = resolve_selected_form_id(selection, mode=_require_mode(mode), view_id=view_id)
    return get_draft_form_runtime(
        organization=organization,
        application_id=application_id,
        entity_id=entity_id,
        form_id=form_id,
        mode=mode,
    )


def get_published_selected_form_runtime(
    *,
    organization: Organization,
    membership: Membership,
    actor: User,
    entity_id: UUID,
    mode: str | None,
    record_id: UUID | None,
    read_decision: GrantDecision | None,
    view_id: UUID | None = None,
) -> dict[str, Any]:
    _entity, selection = get_published_form_selection(
        organization=organization,
        entity_id=entity_id,
    )
    form_id = resolve_selected_form_id(selection, mode=_require_mode(mode), view_id=view_id)
    return get_published_form_runtime(
        organization=organization,
        membership=membership,
        actor=actor,
        entity_id=entity_id,
        form_id=form_id,
        mode=mode,
        record_id=record_id,
        read_decision=read_decision,
    )


def get_draft_form_runtime(
    *,
    organization: Organization,
    application_id: UUID,
    entity_id: UUID,
    form_id: UUID,
    mode: str | None,
) -> dict[str, Any]:
    resolved_mode = _require_mode(mode)
    application = Application.objects.filter(
        organization=organization,
        pk=application_id,
    ).first()
    if application is None:
        raise ValidationError({"application": "Application not found."})
    entity = _active_entity(organization=organization, entity_id=entity_id)
    if entity.application_id != application.id:
        raise ValidationError({"entity": "Entity not found."})
    form = _active_form(
        organization=organization,
        entity=entity,
        form_id=form_id,
        application_id=application.id,
    )
    definition = parse_form_definition(
        form.draft_definition,
        form_id=form.id,
        entity_id=entity.id,
    )
    if resolved_mode not in definition["modes"]:
        raise ValidationError({"mode": "This form does not support that mode."})
    field_map = _draft_field_map(organization=organization, entity=entity)
    values = {}
    if resolved_mode == "create":
        values = _create_defaults(
            organization=organization,
            entity=entity,
            schema_version=None,
            field_map=field_map,
        )
    return _project_runtime(
        form=form,
        definition=definition,
        field_map=field_map,
        mode=resolved_mode,
        source="draft",
        form_version_id=form.active_version_id,
        schema_version_id=entity.active_version_id,
        values=values,
        readable=None,
        writable=None,
        record_id=None,
        record_version=None,
        organization=organization,
    )


def get_published_form_runtime(
    *,
    organization: Organization,
    membership: Membership,
    actor: User,
    entity_id: UUID,
    form_id: UUID,
    mode: str | None,
    record_id: UUID | None,
    read_decision: GrantDecision | None,
) -> dict[str, Any]:
    resolved_mode = _require_mode(mode)
    entity = _active_entity(organization=organization, entity_id=entity_id)
    application = entity.application
    if application.active_version_id is None:
        raise ValidationError({"form": "Form not found."})
    form = _active_form(organization=organization, entity=entity, form_id=form_id)
    if form.active_version is None:
        raise ValidationError({"form": "Form not found."})
    definition = parse_form_definition(
        form.active_version.schema,
        form_id=form.id,
        entity_id=entity.id,
    )
    if resolved_mode not in definition["modes"]:
        raise ValidationError({"mode": "This form does not support that mode."})
    if resolved_mode == "create":
        if record_id is not None:
            raise ValidationError({"recordId": "Create forms do not accept a record ID."})
        if application.status in {
            Application.Status.UNPUBLISHED,
            Application.Status.ARCHIVED,
            Application.Status.DRAFT,
        }:
            raise ValidationError({"non_field_errors": CREATE_DENIED})
        if entity.active_version is None:
            raise ValidationError({"form": "Form not found."})
        field_map = _published_field_map(
            organization=organization,
            entity=entity,
            schema_version=entity.active_version,
        )
        values = _create_defaults(
            organization=organization,
            entity=entity,
            schema_version=entity.active_version,
            field_map=field_map,
        )
        record = None
    else:
        if record_id is None:
            raise ValidationError({"recordId": "Enter a record ID."})
        if read_decision is None:
            raise ValidationError({"record": "Record not found."})
        record = get_entity_record(
            organization=organization,
            actor=actor,
            decision=read_decision,
            record_id=record_id,
        )
        if record.entity_id != entity.id:
            raise ValidationError({"record": "Record not found."})
        schema_version = record.schema_version
        field_map = _published_field_map(
            organization=organization,
            entity=entity,
            schema_version=schema_version,
        )
        values = mask_record_data(membership=membership, data=record.data)
    field_ids = [UUID(field_id) for field_id in field_map]
    readable = readable_field_ids(membership=membership, field_ids=field_ids)
    writable = writable_field_ids(membership=membership, field_ids=field_ids)
    return _project_runtime(
        form=form,
        definition=definition,
        field_map=field_map,
        mode=resolved_mode,
        source="published",
        form_version_id=form.active_version_id,
        schema_version_id=entity.active_version_id if record is None else record.schema_version_id,
        values=values,
        readable=readable,
        writable=writable,
        record_id=None if record is None else record.id,
        record_version=None if record is None else record.record_version,
        organization=organization,
        membership=membership,
        actor=actor,
    )

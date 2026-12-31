"""Format-version-1 form layout. Entity fields stay outside this document."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

FORM_FORMAT_VERSION = 1
FORM_MODES = ("create", "edit", "view")
NODE_KINDS = ("section", "group", "columns", "field")
MAX_LAYOUT_DEPTH = 8
MAX_LAYOUT_NODES = 200
DEFINITION_KEYS = ("formatVersion", "formId", "entityId", "name", "modes", "layout")
CONTAINER_KEYS = {
    "section": ("id", "kind", "label", "children"),
    "group": ("id", "kind", "label", "children"),
    "columns": ("id", "kind", "count", "children"),
    "field": ("id", "kind", "fieldId", "span"),
}


def _require_uuid(value: Any, message: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise ValidationError({"layout": message}) from exc


def _require_label(value: Any, field: str) -> str:
    if not isinstance(value, str):
        raise ValidationError({field: "Enter a form label."})
    label = value.strip()
    if not label or len(label) > 120:
        raise ValidationError({field: "Enter a form label of 120 characters or fewer."})
    return label


def parse_form_definition(
    document: Any,
    *,
    form_id: UUID | None = None,
    entity_id: UUID | None = None,
) -> dict[str, Any]:
    if not isinstance(document, dict):
        raise ValidationError({"definition": "Form definition must be an object."})
    unknown = sorted(set(document) - set(DEFINITION_KEYS))
    if unknown:
        raise ValidationError({"definition": "Form definition contains unsupported keys."})
    missing = [key for key in DEFINITION_KEYS if key not in document]
    if missing:
        raise ValidationError({"definition": "Form definition is missing required keys."})
    if document["formatVersion"] != FORM_FORMAT_VERSION:
        raise ValidationError({"formatVersion": "Unsupported form format version."})
    resolved_form_id = _require_uuid(document["formId"], "Form IDs must be UUIDs.")
    resolved_entity_id = _require_uuid(document["entityId"], "Entity IDs must be UUIDs.")
    if form_id is not None and resolved_form_id != str(form_id):
        raise ValidationError({"formId": "Form ID must match this form."})
    if entity_id is not None and resolved_entity_id != str(entity_id):
        raise ValidationError({"entityId": "Entity ID must match this form."})
    modes = document["modes"]
    if not isinstance(modes, list) or not modes:
        raise ValidationError({"modes": "Enter at least one form mode."})
    normalized_modes: list[str] = []
    for mode in modes:
        if mode not in FORM_MODES:
            raise ValidationError({"modes": "Enter a supported form mode."})
        if mode in normalized_modes:
            raise ValidationError({"modes": "Form modes must be unique."})
        normalized_modes.append(mode)
    layout = document["layout"]
    if not isinstance(layout, list):
        raise ValidationError({"layout": "Form layout must be a list of nodes."})
    state = {"nodes": 0, "ids": set(), "fields": set()}
    parsed_layout = [_parse_node(node, depth=1, state=state) for node in layout]
    return {
        "formatVersion": FORM_FORMAT_VERSION,
        "formId": resolved_form_id,
        "entityId": resolved_entity_id,
        "name": _require_label(document["name"], "name"),
        "modes": normalized_modes,
        "layout": parsed_layout,
    }


def collect_layout_field_ids(definition: dict[str, Any]) -> list[str]:
    field_ids: list[str] = []

    def _walk(nodes: list[dict[str, Any]]) -> None:
        for node in nodes:
            if node["kind"] == "field":
                field_ids.append(node["fieldId"])
            else:
                _walk(node["children"])

    _walk(definition["layout"])
    return field_ids


def _parse_node(node: Any, *, depth: int, state: dict[str, Any]) -> dict[str, Any]:
    if depth > MAX_LAYOUT_DEPTH:
        raise ValidationError({"layout": "Form layout exceeds the maximum depth."})
    if not isinstance(node, dict):
        raise ValidationError({"layout": "Form layout nodes must be objects."})
    kind = node.get("kind")
    if kind not in NODE_KINDS:
        raise ValidationError({"layout": "Enter a supported layout node kind."})
    unknown = sorted(set(node) - set(CONTAINER_KEYS[kind]))
    if unknown:
        raise ValidationError({"layout": "Layout nodes contain unsupported keys."})
    missing = [key for key in CONTAINER_KEYS[kind] if key not in node]
    if missing:
        raise ValidationError({"layout": "Layout nodes are missing required keys."})
    node_id = _require_uuid(node["id"], "Layout node IDs must be UUIDs.")
    if node_id in state["ids"]:
        raise ValidationError({"layout": "Layout node IDs must be unique."})
    state["ids"].add(node_id)
    state["nodes"] += 1
    if state["nodes"] > MAX_LAYOUT_NODES:
        raise ValidationError({"layout": "Form layout exceeds the maximum node count."})
    if kind == "field":
        field_id = _require_uuid(node["fieldId"], "Field IDs must be UUIDs.")
        if field_id in state["fields"]:
            raise ValidationError({"layout": "Each field can appear only once on a form."})
        state["fields"].add(field_id)
        span = node["span"]
        if not isinstance(span, int) or isinstance(span, bool) or span < 1 or span > 12:
            raise ValidationError({"layout": "Field span must be an integer from 1 to 12."})
        return {"id": node_id, "kind": "field", "fieldId": field_id, "span": span}
    children = node["children"]
    if not isinstance(children, list):
        raise ValidationError({"layout": "Layout children must be a list."})
    parsed: dict[str, Any] = {
        "id": node_id,
        "kind": kind,
        "children": [_parse_node(child, depth=depth + 1, state=state) for child in children],
    }
    if kind == "columns":
        count = node["count"]
        if not isinstance(count, int) or isinstance(count, bool) or count < 1 or count > 4:
            raise ValidationError({"layout": "Column count must be an integer from 1 to 4."})
        parsed["count"] = count
        return parsed
    parsed["label"] = _require_label(node["label"], "layout")
    return parsed

"""Format-version-1 view definition. Entity fields stay outside this document."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from django.core.exceptions import ValidationError

from records.query_ast import parse_query_ast
from records.query_request import MAX_SORT_FIELDS

VIEW_FORMAT_VERSION = 1
VIEW_KINDS = ("grid",)
VIEW_ACTIONS = ("create", "edit", "view", "delete")
FORM_REF_KEYS = ("create", "edit", "view")
MAX_VIEW_COLUMNS = 40
DEFINITION_KEYS = (
    "formatVersion",
    "viewId",
    "entityId",
    "name",
    "kind",
    "columns",
    "sort",
    "filter",
    "actions",
    "forms",
)
COLUMN_KEYS = ("fieldId", "label")
SORT_KEYS = ("fieldId", "direction")
SORT_DIRECTIONS = frozenset({"asc", "desc"})


def _require_uuid(value: Any, message: str) -> str:
    try:
        return str(UUID(str(value)))
    except (TypeError, ValueError) as exc:
        raise ValidationError({"definition": message}) from exc


def _require_label(value: Any, field: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise ValidationError({field: "Enter a view label."})
    label = value.strip()
    if not label:
        if allow_empty:
            return ""
        raise ValidationError({field: "Enter a view label of 120 characters or fewer."})
    if len(label) > 120:
        raise ValidationError({field: "Enter a view label of 120 characters or fewer."})
    return label


def parse_view_definition(
    document: Any,
    *,
    view_id: UUID | None = None,
    entity_id: UUID | None = None,
) -> dict[str, Any]:
    if not isinstance(document, dict):
        raise ValidationError({"definition": "View definition must be an object."})
    unknown = sorted(set(document) - set(DEFINITION_KEYS))
    if unknown:
        raise ValidationError({"definition": "View definition contains unsupported keys."})
    missing = [key for key in DEFINITION_KEYS if key not in document]
    if missing:
        raise ValidationError({"definition": "View definition is missing required keys."})
    if document["formatVersion"] != VIEW_FORMAT_VERSION:
        raise ValidationError({"formatVersion": "Unsupported view format version."})
    resolved_view_id = _require_uuid(document["viewId"], "View IDs must be UUIDs.")
    resolved_entity_id = _require_uuid(document["entityId"], "Entity IDs must be UUIDs.")
    if view_id is not None and resolved_view_id != str(view_id):
        raise ValidationError({"viewId": "View ID must match this view."})
    if entity_id is not None and resolved_entity_id != str(entity_id):
        raise ValidationError({"entityId": "Entity ID must match this view."})
    kind = document["kind"]
    if kind not in VIEW_KINDS:
        raise ValidationError({"kind": "Enter a supported view kind."})
    return {
        "formatVersion": VIEW_FORMAT_VERSION,
        "viewId": resolved_view_id,
        "entityId": resolved_entity_id,
        "name": _require_label(document["name"], "name"),
        "kind": kind,
        "columns": _parse_columns(document["columns"]),
        "sort": _parse_sort(document["sort"]),
        "filter": _parse_filter(document["filter"]),
        "actions": _parse_actions(document["actions"]),
        "forms": _parse_forms(document["forms"]),
    }


def collect_view_field_ids(definition: dict[str, Any]) -> list[str]:
    field_ids: list[str] = []
    seen: set[str] = set()
    for column in definition["columns"]:
        if column["fieldId"] not in seen:
            seen.add(column["fieldId"])
            field_ids.append(column["fieldId"])
    for item in definition["sort"]:
        if item["fieldId"] not in seen:
            seen.add(item["fieldId"])
            field_ids.append(item["fieldId"])
    if definition["filter"] is not None:
        for field_id in _collect_filter_field_ids(definition["filter"]):
            if field_id not in seen:
                seen.add(field_id)
                field_ids.append(field_id)
    return field_ids


def collect_view_form_ids(definition: dict[str, Any]) -> list[str]:
    return [form_id for form_id in definition["forms"].values() if form_id]


def _parse_columns(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list) or not value:
        raise ValidationError({"columns": "Enter at least one view column."})
    if len(value) > MAX_VIEW_COLUMNS:
        raise ValidationError({"columns": "Views accept at most 40 columns."})
    columns: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, dict) or set(item) != set(COLUMN_KEYS):
            raise ValidationError({"columns": "Each column needs fieldId and label."})
        field_id = _require_uuid(item["fieldId"], "Field IDs must be UUIDs.")
        if field_id in seen:
            raise ValidationError({"columns": "Column field IDs must be unique."})
        seen.add(field_id)
        columns.append(
            {
                "fieldId": field_id,
                "label": _require_label(item["label"], "columns", allow_empty=True),
            }
        )
    return columns


def _parse_sort(value: Any) -> list[dict[str, str]]:
    if not isinstance(value, list):
        raise ValidationError({"sort": "Sort must be a list of field directions."})
    if len(value) > MAX_SORT_FIELDS:
        raise ValidationError({"sort": "Views accept at most 3 sort fields."})
    sort: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, dict) or set(item) != set(SORT_KEYS):
            raise ValidationError({"sort": "Each sort entry needs fieldId and direction."})
        field_id = _require_uuid(item["fieldId"], "Field IDs must be UUIDs.")
        direction = item["direction"]
        if direction not in SORT_DIRECTIONS:
            raise ValidationError({"sort": "Sort direction must be asc or desc."})
        if field_id in seen:
            raise ValidationError({"sort": "Sort field IDs must be unique."})
        seen.add(field_id)
        sort.append({"fieldId": field_id, "direction": direction})
    return sort


def _parse_filter(value: Any) -> dict[str, Any] | None:
    if value is None:
        return None
    try:
        return parse_query_ast(value)
    except ValidationError as exc:
        raise ValidationError({"filter": "View filters must use the query language."}) from exc


def _parse_actions(value: Any) -> list[str]:
    if not isinstance(value, list):
        raise ValidationError({"actions": "View actions must be a list."})
    actions: list[str] = []
    for item in value:
        if item not in VIEW_ACTIONS:
            raise ValidationError({"actions": "Enter a supported view action."})
        if item in actions:
            raise ValidationError({"actions": "View actions must be unique."})
        actions.append(item)
    return actions


def _parse_forms(value: Any) -> dict[str, str | None]:
    if not isinstance(value, dict):
        raise ValidationError({"forms": "View form references must be an object."})
    unknown = sorted(set(value) - set(FORM_REF_KEYS))
    if unknown:
        raise ValidationError({"forms": "View form references contain unsupported keys."})
    missing = [key for key in FORM_REF_KEYS if key not in value]
    if missing:
        raise ValidationError({"forms": "View form references must include create, edit and view."})
    parsed: dict[str, str | None] = {}
    for key in FORM_REF_KEYS:
        item = value[key]
        parsed[key] = None if item is None else _require_uuid(item, "Form IDs must be UUIDs.")
    return parsed


def _collect_filter_field_ids(node: Any) -> list[str]:
    found: list[str] = []
    if isinstance(node, dict):
        value = node.get("fieldId")
        if value:
            try:
                found.append(str(UUID(str(value))))
            except TypeError, ValueError:
                pass
        left = node.get("left")
        if isinstance(left, dict) and left.get("fieldId"):
            try:
                found.append(str(UUID(str(left["fieldId"]))))
            except TypeError, ValueError:
                pass
        right = node.get("right")
        if isinstance(right, dict) and right.get("fieldId"):
            try:
                found.append(str(UUID(str(right["fieldId"]))))
            except TypeError, ValueError:
                pass
        for child in node.values():
            found.extend(_collect_filter_field_ids(child))
    elif isinstance(node, list):
        for child in node:
            found.extend(_collect_filter_field_ids(child))
    unique: list[str] = []
    seen: set[str] = set()
    for field_id in found:
        if field_id not in seen:
            seen.add(field_id)
            unique.append(field_id)
    return unique

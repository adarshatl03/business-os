from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError

from entities.choice_fields import canonical_option_id
from records.canonical import canonical_field_id
from records.query_ast import (
    MAX_IN_VALUES,
    MULTI_QUERY_TYPE,
    NULL_ONLY_QUERY_TYPE,
    parse_query_ast,
    query_type_for_field,
)

REQUEST_KEYS = frozenset(
    {"filter", "search", "sort", "select", "pageSize", "cursor", "relationshipDepth"}
)
DEFAULT_PAGE_SIZE = 50
MAX_PAGE_SIZE = 100
MAX_SORT_FIELDS = 3
MAX_FILTER_TEXT = 200
MAX_RELATIONSHIP_DEPTH = 1
SORT_DIRECTIONS = frozenset({"asc", "desc"})
UNSORTABLE_QUERY_TYPES = frozenset({MULTI_QUERY_TYPE, NULL_ONLY_QUERY_TYPE})


def validate_query_request(
    request: Any,
    *,
    fields: list[dict[str, Any]],
) -> dict[str, Any]:
    if not isinstance(request, dict):
        raise ValidationError({"query": "Query requests must be objects."})
    extra = sorted(set(request) - REQUEST_KEYS)
    if extra:
        raise ValidationError({"query": "Query requests reject unknown keys."})
    catalog = _query_catalog(fields)
    canonical: dict[str, Any] = {
        "filter": None,
        "search": None,
        "sort": [],
        "select": None,
        "pageSize": DEFAULT_PAGE_SIZE,
        "cursor": None,
        "relationshipDepth": 0,
    }
    if "search" in request:
        canonical["search"] = _validate_search(request["search"])
    if "filter" in request and request["filter"] is not None:
        parsed = parse_query_ast(request["filter"], fields=list(catalog.values()))
        _validate_filter_values(parsed, catalog=catalog)
        canonical["filter"] = parsed
    if "sort" in request:
        canonical["sort"] = _validate_sort(request["sort"], catalog=catalog)
    if "select" in request:
        canonical["select"] = _validate_select(request["select"], catalog=catalog)
    if "pageSize" in request:
        canonical["pageSize"] = _validate_page_size(request["pageSize"])
    if "cursor" in request:
        canonical["cursor"] = _validate_cursor(request["cursor"])
    if "relationshipDepth" in request:
        canonical["relationshipDepth"] = _validate_relationship_depth(request["relationshipDepth"])
    return canonical


def _query_catalog(fields: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    catalog: dict[str, dict[str, Any]] = {}
    for field in fields:
        field_id = canonical_field_id(field["id"])
        status = field.get("status", "active")
        if status == "archived":
            continue
        catalog[field_id] = {
            "id": field_id,
            "type": field["type"],
            "configuration": field.get("configuration") or {},
            "optionIds": {
                canonical_option_id(option_id) for option_id in field.get("optionIds") or []
            },
            "queryType": query_type_for_field(field["type"]),
        }
    return catalog


def _validate_sort(value: Any, *, catalog: dict[str, dict[str, Any]]) -> list[dict[str, str]]:
    if not isinstance(value, list):
        raise ValidationError({"sort": "Sort must be a list of field directions."})
    if len(value) > MAX_SORT_FIELDS:
        raise ValidationError({"sort": "Queries accept at most 3 sort fields."})
    canonical: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in value:
        if not isinstance(item, dict) or set(item) != {"fieldId", "direction"}:
            raise ValidationError({"sort": "Each sort entry needs fieldId and direction."})
        field_id = _require_query_field(item["fieldId"], catalog=catalog, key="sort")
        direction = item["direction"]
        if direction not in SORT_DIRECTIONS:
            raise ValidationError({"sort": "Sort direction must be asc or desc."})
        if catalog[field_id]["queryType"] in UNSORTABLE_QUERY_TYPES:
            raise ValidationError({"sort": "That field type cannot be used as a sort key."})
        if field_id in seen:
            raise ValidationError({"sort": "Sort field IDs must be unique."})
        seen.add(field_id)
        canonical.append({"fieldId": field_id, "direction": direction})
    return canonical


def _validate_select(value: Any, *, catalog: dict[str, dict[str, Any]]) -> list[str]:
    if not isinstance(value, list) or not value:
        raise ValidationError({"select": "Select must be a non-empty list of field IDs."})
    canonical: list[str] = []
    seen: set[str] = set()
    for item in value:
        field_id = _require_query_field(item, catalog=catalog, key="select")
        if field_id in seen:
            raise ValidationError({"select": "Select field IDs must be unique."})
        seen.add(field_id)
        canonical.append(field_id)
    return canonical


def _validate_page_size(value: Any) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError({"pageSize": "pageSize must be a JSON integer."})
    if value < 1 or value > MAX_PAGE_SIZE:
        raise ValidationError({"pageSize": "pageSize must be between 1 and 100."})
    return value


def _validate_search(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValidationError({"search": "search must be a string."})
    if value == "":
        return None
    if len(value) > MAX_FILTER_TEXT:
        raise ValidationError({"search": "search accepts at most 200 characters."})
    return value


def _validate_cursor(value: Any) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value:
        raise ValidationError({"cursor": "cursor must be null or a non-empty string."})
    return value


def _validate_relationship_depth(value: Any) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError({"relationshipDepth": "relationshipDepth must be a JSON integer."})
    if value < 0 or value > MAX_RELATIONSHIP_DEPTH:
        raise ValidationError({"relationshipDepth": "relationshipDepth must be 0 or 1."})
    return value


def _require_query_field(
    value: Any,
    *,
    catalog: dict[str, dict[str, Any]],
    key: str,
) -> str:
    field_id = canonical_field_id(value)
    if field_id not in catalog:
        raise ValidationError({key: "Query field IDs must match configured fields."})
    return field_id


def _validate_filter_values(
    node: dict[str, Any],
    *,
    catalog: dict[str, dict[str, Any]],
) -> None:
    op = node["op"]
    if op in {"and", "or", "not"}:
        for child in node["args"]:
            _validate_filter_values(child, catalog=catalog)
        return
    field = catalog[node["left"]["fieldId"]]
    if op in {"is_null", "is_missing"}:
        return
    right = node["right"]
    if "fieldId" in right:
        return
    _validate_literal_against_field(op, right["value"], field=field)


def _validate_literal_against_field(op: str, value: Any, *, field: dict[str, Any]) -> None:
    query_type = field["queryType"]
    if op == "in":
        if len(value) > MAX_IN_VALUES:
            raise ValidationError({"filter": "in lists accept at most 50 values."})
        for item in value:
            _validate_single_filter_value(item, field=field, query_type=query_type)
        return
    _validate_single_filter_value(value, field=field, query_type=query_type)


def _validate_single_filter_value(
    value: Any,
    *,
    field: dict[str, Any],
    query_type: str,
) -> None:
    if query_type == "text":
        if not isinstance(value, str) or len(value) > MAX_FILTER_TEXT:
            raise ValidationError({"filter": "Text filter values accept at most 200 characters."})
        return
    option_ids = field["optionIds"]
    if query_type == "option":
        if option_ids and value not in option_ids:
            raise ValidationError({"filter": "Option filter values must match configured options."})
        return
    if query_type == MULTI_QUERY_TYPE:
        values = value if isinstance(value, list) else [value]
        if option_ids and any(item not in option_ids for item in values):
            raise ValidationError({"filter": "Option filter values must match configured options."})

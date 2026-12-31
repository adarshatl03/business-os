from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError
from django.db.models import BooleanField, DecimalField, F, IntegerField, Q, QuerySet
from django.db.models.fields.json import KeyTextTransform, KeyTransform
from django.db.models.functions import Cast

from records.models import EntityRecord
from records.query_ast import query_type_for_field
from records.query_request import validate_query_request

DECIMAL_FIELD = DecimalField(max_digits=38, decimal_places=10)
RANGE_OPS = frozenset({"gt", "gte", "lt", "lte"})


def compile_record_query(
    queryset: QuerySet[EntityRecord],
    request: Any,
    *,
    fields: list[dict[str, Any]],
) -> tuple[QuerySet[EntityRecord], dict[str, Any]]:
    canonical = validate_query_request(request, fields=fields)
    catalog = {
        field["id"]: field for field in fields if field.get("status", "active") != "archived"
    }
    compiled = queryset
    annotations = _needed_annotations(canonical, catalog=catalog)
    if annotations:
        compiled = compiled.annotate(**annotations)
    if canonical["filter"] is not None:
        compiled = compiled.filter(_compile_node(canonical["filter"], catalog=catalog))
    compiled = _apply_sort(compiled, canonical["sort"])
    return compiled, canonical


def _needed_annotations(
    canonical: dict[str, Any],
    *,
    catalog: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    aliases: dict[str, Any] = {}
    if canonical["filter"] is not None:
        aliases.update(_filter_annotations(canonical["filter"], catalog=catalog))
    for item in canonical["sort"]:
        field_id = item["fieldId"]
        aliases[_alias(field_id)] = _typed_extract(
            field_id,
            query_type=query_type_for_field(catalog[field_id]["type"]),
        )
    return aliases


def _filter_annotations(
    node: dict[str, Any],
    *,
    catalog: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    op = node["op"]
    if op in {"and", "or", "not"}:
        aliases: dict[str, Any] = {}
        for child in node["args"]:
            aliases.update(_filter_annotations(child, catalog=catalog))
        return aliases
    needs_text_contains = (
        op == "contains"
        and query_type_for_field(catalog[node["left"]["fieldId"]]["type"]) != "option_list"
    )
    if (
        not needs_text_contains
        and op not in RANGE_OPS
        and not (
            op in {"eq", "ne"}
            and isinstance(node.get("right"), dict)
            and "fieldId" in node["right"]
        )
    ):
        return {}
    field_id = node["left"]["fieldId"]
    query_type = query_type_for_field(catalog[field_id]["type"])
    aliases = {_alias(field_id): _typed_extract(field_id, query_type=query_type)}
    right = node.get("right")
    if isinstance(right, dict) and "fieldId" in right:
        aliases[_alias(right["fieldId"])] = _typed_extract(
            right["fieldId"],
            query_type=query_type,
        )
    return aliases


def _compile_node(node: dict[str, Any], *, catalog: dict[str, dict[str, Any]]) -> Q:
    op = node["op"]
    if op == "and":
        combined = Q()
        for child in node["args"]:
            combined &= _compile_node(child, catalog=catalog)
        return combined
    if op == "or":
        combined = Q()
        for index, child in enumerate(node["args"]):
            clause = _compile_node(child, catalog=catalog)
            combined = clause if index == 0 else combined | clause
        return combined
    if op == "not":
        return ~_compile_node(node["args"][0], catalog=catalog)
    field_id = node["left"]["fieldId"]
    if op == "is_missing":
        return ~Q(data__has_key=field_id)
    if op == "is_null":
        return Q(data__has_key=field_id) & Q(**{f"data__{field_id}": None})
    present = Q(data__has_key=field_id) & ~Q(**{f"data__{field_id}": None})
    right = node["right"]
    if "fieldId" in right:
        return (
            present
            & Q(data__has_key=right["fieldId"])
            & ~Q(**{f"data__{right['fieldId']}": None})
            & _field_compare(op, field_id, right["fieldId"])
        )
    query_type = query_type_for_field(catalog[field_id]["type"])
    return present & _literal_compare(
        op,
        field_id,
        right["value"],
        query_type=query_type,
    )


def _literal_compare(op: str, field_id: str, value: Any, *, query_type: str) -> Q:
    if op == "eq":
        return Q(**{f"data__{field_id}": value})
    if op == "ne":
        return ~Q(**{f"data__{field_id}": value})
    if op == "in":
        combined = Q()
        for index, item in enumerate(value):
            clause = Q(**{f"data__{field_id}": item})
            combined = clause if index == 0 else combined | clause
        return combined
    if op == "contains":
        if query_type == "option_list":
            return Q(**{f"data__{field_id}__contains": [value]})
        return Q(**{f"{_alias(field_id)}__contains": value})
    if op in RANGE_OPS:
        return Q(**{f"{_alias(field_id)}__{op}": value})
    raise ValidationError({"filter": "Enter an allowlisted query operator."})


def _field_compare(op: str, left_id: str, right_id: str) -> Q:
    if op == "eq":
        return Q(**{_alias(left_id): F(_alias(right_id))})
    if op == "ne":
        return ~Q(**{_alias(left_id): F(_alias(right_id))})
    raise ValidationError({"filter": "Enter an allowlisted query operator."})


def _apply_sort(
    queryset: QuerySet[EntityRecord],
    sort: list[dict[str, str]],
) -> QuerySet[EntityRecord]:
    order = []
    for item in sort:
        expression = F(_alias(item["fieldId"]))
        if item["direction"] == "desc":
            order.append(expression.desc(nulls_last=True))
        else:
            order.append(expression.asc(nulls_last=True))
    order.append(F("id").asc())
    return queryset.order_by(*order)


def _alias(field_id: str) -> str:
    return f"_q_{field_id.replace('-', '')}"


def _typed_extract(field_id: str, *, query_type: str) -> Any:
    text = KeyTextTransform(field_id, "data")
    if query_type == "integer":
        return Cast(text, IntegerField())
    if query_type in {"decimal", "currency", "percentage"}:
        return Cast(text, DECIMAL_FIELD)
    if query_type == "boolean":
        return Cast(KeyTransform(field_id, "data"), BooleanField())
    return text

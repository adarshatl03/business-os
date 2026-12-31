from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any

from django.core.exceptions import ValidationError

from entities.choice_fields import canonical_option_id
from entities.date_fields import (
    canonical_datetime,
    parse_date_value,
    parse_datetime_value,
    parse_time_value,
)
from entities.lookup_fields import canonical_lookup_id
from entities.numeric_fields import SAFE_INTEGER_MAX, SAFE_INTEGER_MIN
from records.canonical import canonical_field_id, field_state

BOOLEAN_OPS = frozenset({"and", "or", "not"})
COMPARE_OPS = frozenset({"eq", "ne"})
RANGE_OPS = frozenset({"gt", "gte", "lt", "lte"})
LIST_OPS = frozenset({"in"})
CONTAINS_OPS = frozenset({"contains"})
NULL_OPS = frozenset({"is_null", "is_missing"})
ALLOWLISTED_OPS = BOOLEAN_OPS | COMPARE_OPS | RANGE_OPS | LIST_OPS | CONTAINS_OPS | NULL_OPS

LITERAL_TYPES = frozenset(
    {
        "text",
        "integer",
        "decimal",
        "currency",
        "percentage",
        "date",
        "time",
        "datetime",
        "boolean",
        "option",
        "lookup",
        "user",
    }
)
RANGE_LITERAL_TYPES = frozenset(
    {"integer", "decimal", "currency", "percentage", "date", "time", "datetime"}
)
SCALAR_QUERY_TYPES = frozenset(LITERAL_TYPES)
MULTI_QUERY_TYPE = "option_list"
NULL_ONLY_QUERY_TYPE = "null_only"
PARSE_DEPTH_GUARD = 32
MAX_QUERY_DEPTH = 10
MAX_QUERY_NODES = 100
MAX_IN_VALUES = 50
MAX_EVAL_STEPS = 100

FIELD_QUERY_TYPES = {
    "text": "text",
    "multiline": "text",
    "email": "text",
    "url": "text",
    "phone": "text",
    "auto_number": "text",
    "workflow_status": "text",
    "integer": "integer",
    "decimal": "decimal",
    "currency": "currency",
    "percentage": "percentage",
    "date": "date",
    "time": "time",
    "datetime": "datetime",
    "created_at": "datetime",
    "updated_at": "datetime",
    "dropdown": "option",
    "radio": "option",
    "boolean": "boolean",
    "user": "user",
    "created_by": "user",
    "updated_by": "user",
    "lookup": "lookup",
    "record_id": "lookup",
    "checkbox_group": MULTI_QUERY_TYPE,
    "multi_select": MULTI_QUERY_TYPE,
    "attachment": NULL_ONLY_QUERY_TYPE,
}

_DECIMAL_LITERAL = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$")
_NODE_KEYS = {
    "and": frozenset({"op", "args"}),
    "or": frozenset({"op", "args"}),
    "not": frozenset({"op", "args"}),
    "eq": frozenset({"op", "left", "right"}),
    "ne": frozenset({"op", "left", "right"}),
    "gt": frozenset({"op", "left", "right"}),
    "gte": frozenset({"op", "left", "right"}),
    "lt": frozenset({"op", "left", "right"}),
    "lte": frozenset({"op", "left", "right"}),
    "in": frozenset({"op", "left", "right"}),
    "contains": frozenset({"op", "left", "right"}),
    "is_null": frozenset({"op", "left"}),
    "is_missing": frozenset({"op", "left"}),
}


def query_type_for_field(field_type: str) -> str:
    query_type = FIELD_QUERY_TYPES.get(field_type)
    if query_type is None:
        raise ValidationError({"filter": "Enter a supported field type."})
    return query_type


def operators_for_query_type(query_type: str) -> frozenset[str]:
    if query_type == NULL_ONLY_QUERY_TYPE:
        return NULL_OPS
    operators = set(COMPARE_OPS | LIST_OPS | NULL_OPS)
    if query_type in RANGE_LITERAL_TYPES:
        operators.update(RANGE_OPS)
    if query_type == "text":
        operators.update(CONTAINS_OPS)
    if query_type == MULTI_QUERY_TYPE:
        operators.update(CONTAINS_OPS)
    return frozenset(operators)


def parse_query_ast(
    node: Any,
    *,
    fields: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    catalog = _field_catalog(fields)
    parsed = _parse_expression(node, catalog=catalog, depth=1)
    if _node_count(parsed) > MAX_QUERY_NODES:
        raise ValidationError({"filter": "Query exceeds the maximum node count."})
    return parsed


def evaluate_query_ast(
    node: Any,
    *,
    payload: dict[str, Any],
    fields: list[dict[str, Any]],
) -> bool:
    catalog = _field_catalog(fields)
    if catalog is None:
        raise ValidationError({"filter": "Query evaluation requires field metadata."})
    parsed = parse_query_ast(node, fields=fields)
    return _evaluate(parsed, payload=payload, catalog=catalog, visits=[0])


def _field_catalog(
    fields: list[dict[str, Any]] | None,
) -> dict[str, dict[str, Any]] | None:
    if fields is None:
        return None
    catalog: dict[str, dict[str, Any]] = {}
    for field in fields:
        field_id = canonical_field_id(field["id"])
        catalog[field_id] = {
            "id": field_id,
            "type": field["type"],
            "queryType": query_type_for_field(field["type"]),
            "configuration": field.get("configuration") or {},
        }
    return catalog


def _parse_expression(
    node: Any,
    *,
    catalog: dict[str, dict[str, Any]] | None,
    depth: int,
) -> dict[str, Any]:
    if depth > PARSE_DEPTH_GUARD:
        raise ValidationError({"filter": "Query nesting exceeds the parser safety bound."})
    if depth > MAX_QUERY_DEPTH:
        raise ValidationError({"filter": "Query nesting exceeds the maximum depth."})
    if not isinstance(node, dict):
        raise ValidationError({"filter": "Query expressions must be objects."})
    op = node.get("op")
    if not isinstance(op, str) or op not in ALLOWLISTED_OPS:
        raise ValidationError({"filter": "Enter an allowlisted query operator."})
    extra = sorted(set(node) - _NODE_KEYS[op])
    if extra:
        raise ValidationError({"filter": "Query expressions reject unknown keys."})
    if op in {"and", "or"}:
        return _parse_combinator(op, node, catalog=catalog, depth=depth)
    if op == "not":
        return _parse_not(node, catalog=catalog, depth=depth)
    if op in NULL_OPS:
        return _parse_null_check(op, node, catalog=catalog)
    return _parse_predicate(op, node, catalog=catalog)


def _parse_combinator(
    op: str,
    node: dict[str, Any],
    *,
    catalog: dict[str, dict[str, Any]] | None,
    depth: int,
) -> dict[str, Any]:
    args = node.get("args")
    if not isinstance(args, list) or len(args) < 2:
        raise ValidationError({"filter": f"{op} requires two or more nested expressions."})
    return {
        "op": op,
        "args": [_parse_expression(child, catalog=catalog, depth=depth + 1) for child in args],
    }


def _parse_not(
    node: dict[str, Any],
    *,
    catalog: dict[str, dict[str, Any]] | None,
    depth: int,
) -> dict[str, Any]:
    args = node.get("args")
    if not isinstance(args, list) or len(args) != 1:
        raise ValidationError({"filter": "not requires exactly one nested expression."})
    return {
        "op": "not",
        "args": [_parse_expression(args[0], catalog=catalog, depth=depth + 1)],
    }


def _parse_null_check(
    op: str,
    node: dict[str, Any],
    *,
    catalog: dict[str, dict[str, Any]] | None,
) -> dict[str, Any]:
    left = _parse_field_ref(node.get("left"), catalog=catalog)
    _assert_operator_allowed(op, left=left, catalog=catalog)
    return {"op": op, "left": left}


def _parse_predicate(
    op: str,
    node: dict[str, Any],
    *,
    catalog: dict[str, dict[str, Any]] | None,
) -> dict[str, Any]:
    left = _parse_field_ref(node.get("left"), catalog=catalog)
    _assert_operator_allowed(op, left=left, catalog=catalog)
    right = node.get("right")
    if op in COMPARE_OPS and _is_field_ref(right):
        parsed_right = _parse_field_ref(right, catalog=catalog)
        _assert_compatible_fields(left, parsed_right, catalog=catalog)
        return {"op": op, "left": left, "right": parsed_right}
    parsed_right = _parse_literal(
        right,
        op=op,
        left=left,
        catalog=catalog,
    )
    return {"op": op, "left": left, "right": parsed_right}


def _is_field_ref(value: Any) -> bool:
    return isinstance(value, dict) and set(value) == {"fieldId"}


def _parse_field_ref(
    value: Any,
    *,
    catalog: dict[str, dict[str, Any]] | None,
) -> dict[str, str]:
    if not _is_field_ref(value):
        raise ValidationError({"filter": "Field references must use fieldId only."})
    field_id = canonical_field_id(value["fieldId"])
    if catalog is not None and field_id not in catalog:
        raise ValidationError({"filter": "Query field IDs must match configured fields."})
    return {"fieldId": field_id}


def _assert_operator_allowed(
    op: str,
    *,
    left: dict[str, str],
    catalog: dict[str, dict[str, Any]] | None,
) -> None:
    if catalog is None:
        return
    query_type = catalog[left["fieldId"]]["queryType"]
    if op not in operators_for_query_type(query_type):
        raise ValidationError({"filter": "That operator is not allowed for this field type."})


def _assert_compatible_fields(
    left: dict[str, str],
    right: dict[str, str],
    *,
    catalog: dict[str, dict[str, Any]] | None,
) -> None:
    if catalog is None:
        return
    left_type = catalog[left["fieldId"]]["queryType"]
    right_type = catalog[right["fieldId"]]["queryType"]
    if left_type != right_type or left_type == NULL_ONLY_QUERY_TYPE:
        raise ValidationError({"filter": "Field comparisons require compatible types."})


def _expected_literal_type(
    *,
    op: str,
    left: dict[str, str],
    catalog: dict[str, dict[str, Any]] | None,
    literal_type: str,
) -> str:
    if catalog is None:
        if op in RANGE_OPS and literal_type not in RANGE_LITERAL_TYPES:
            raise ValidationError({"filter": "Range operators require an ordered literal type."})
        if op == "contains" and literal_type not in {"text", "option"}:
            raise ValidationError({"filter": "contains requires a text substring or option UUID."})
        if literal_type not in LITERAL_TYPES:
            raise ValidationError({"filter": "Enter a supported query literal type."})
        return literal_type
    query_type = catalog[left["fieldId"]]["queryType"]
    if query_type == MULTI_QUERY_TYPE:
        expected = "option"
    elif query_type in LITERAL_TYPES:
        expected = query_type
    else:
        raise ValidationError({"filter": "That field type does not accept typed literals."})
    if literal_type != expected:
        raise ValidationError({"filter": "Query literals must match the field type."})
    return expected


def _parse_literal(
    value: Any,
    *,
    op: str,
    left: dict[str, str],
    catalog: dict[str, dict[str, Any]] | None,
) -> dict[str, Any]:
    if not isinstance(value, dict) or set(value) != {"type", "value"}:
        raise ValidationError({"filter": "Query literals must declare type and value."})
    literal_type = value["type"]
    if not isinstance(literal_type, str):
        raise ValidationError({"filter": "Enter a supported query literal type."})
    expected = _expected_literal_type(
        op=op,
        left=left,
        catalog=catalog,
        literal_type=literal_type,
    )
    query_type = None if catalog is None else catalog[left["fieldId"]]["queryType"]
    canonical = _canonical_literal_value(
        literal_type=expected,
        raw_value=value["value"],
        op=op,
        query_type=query_type,
        configuration={} if catalog is None else catalog[left["fieldId"]]["configuration"],
    )
    return {"type": expected, "value": canonical}


def _canonical_literal_value(
    *,
    literal_type: str,
    raw_value: Any,
    op: str,
    query_type: str | None,
    configuration: dict[str, Any],
) -> Any:
    if op == "in":
        if not isinstance(raw_value, list) or not raw_value:
            raise ValidationError({"filter": "in requires a non-empty typed list."})
        if len(raw_value) > MAX_IN_VALUES:
            raise ValidationError({"filter": "in lists accept at most 50 values."})
        first_item_is_list = bool(raw_value) and isinstance(raw_value[0], list)
        if query_type == MULTI_QUERY_TYPE or (
            query_type is None and literal_type == "option" and first_item_is_list
        ):
            return [_canonical_option_list(item) for item in raw_value]
        return [
            _canonical_scalar(
                literal_type=literal_type,
                raw_value=item,
                query_type=query_type,
                configuration=configuration,
            )
            for item in raw_value
        ]
    if op == "contains" and (query_type == MULTI_QUERY_TYPE or literal_type == "option"):
        return canonical_option_id(raw_value)
    if query_type == MULTI_QUERY_TYPE:
        return _canonical_option_list(raw_value)
    if literal_type == "option" and isinstance(raw_value, list):
        return _canonical_option_list(raw_value)
    return _canonical_scalar(
        literal_type=literal_type,
        raw_value=raw_value,
        query_type=query_type,
        configuration=configuration,
    )


def _canonical_option_list(raw_value: Any) -> list[str]:
    if not isinstance(raw_value, list):
        raise ValidationError({"filter": "Multi-select equality requires option UUID lists."})
    canonical: list[str] = []
    seen: set[str] = set()
    for item in raw_value:
        option_id = canonical_option_id(item)
        if option_id in seen:
            raise ValidationError({"filter": "Option lists cannot repeat IDs."})
        seen.add(option_id)
        canonical.append(option_id)
    return canonical


def _canonical_scalar(
    *,
    literal_type: str,
    raw_value: Any,
    query_type: str | None,
    configuration: dict[str, Any],
) -> Any:
    if literal_type == "text":
        if not isinstance(raw_value, str):
            raise ValidationError({"filter": "Text query literals must be strings."})
        return raw_value
    if literal_type == "integer":
        if not isinstance(raw_value, int) or isinstance(raw_value, bool):
            raise ValidationError({"filter": "Integer query literals must be JSON integers."})
        if raw_value < SAFE_INTEGER_MIN or raw_value > SAFE_INTEGER_MAX:
            raise ValidationError({"filter": "Integer query literals are outside the safe range."})
        return raw_value
    if literal_type in {"decimal", "currency", "percentage"}:
        return _canonical_decimal(raw_value, configuration=configuration, query_type=query_type)
    if literal_type == "date":
        return parse_date_value(raw_value).isoformat()
    if literal_type == "time":
        return parse_time_value(raw_value).isoformat()
    if literal_type == "datetime":
        return canonical_datetime(parse_datetime_value(raw_value))
    if literal_type == "boolean":
        if not isinstance(raw_value, bool):
            raise ValidationError({"filter": "Boolean query literals must be JSON booleans."})
        return raw_value
    if literal_type == "option":
        return canonical_option_id(raw_value)
    if literal_type in {"lookup", "user"}:
        return canonical_lookup_id(raw_value)
    raise ValidationError({"filter": "Enter a supported query literal type."})


def _canonical_decimal(
    raw_value: Any,
    *,
    configuration: dict[str, Any],
    query_type: str | None,
) -> str:
    if not isinstance(raw_value, str) or not _DECIMAL_LITERAL.fullmatch(raw_value):
        raise ValidationError({"filter": "Decimal query literals must be decimal strings."})
    try:
        parsed = Decimal(raw_value)
    except InvalidOperation as exc:
        raise ValidationError(
            {"filter": "Decimal query literals must be decimal strings."}
        ) from exc
    scale = configuration.get("scale")
    if query_type in {"decimal", "currency", "percentage"} and isinstance(scale, int):
        quantized = parsed.quantize(Decimal("1").scaleb(-scale))
        if quantized == 0:
            quantized = abs(quantized)
        return format(quantized, f".{scale}f")
    return raw_value


def _evaluate(
    node: dict[str, Any],
    *,
    payload: dict[str, Any],
    catalog: dict[str, dict[str, Any]],
    visits: list[int],
) -> bool:
    visits[0] += 1
    if visits[0] > MAX_EVAL_STEPS:
        raise ValidationError({"filter": "Query exceeds the maximum evaluation steps."})
    op = node["op"]
    if op == "and":
        return all(
            _evaluate(child, payload=payload, catalog=catalog, visits=visits)
            for child in node["args"]
        )
    if op == "or":
        return any(
            _evaluate(child, payload=payload, catalog=catalog, visits=visits)
            for child in node["args"]
        )
    if op == "not":
        return not _evaluate(node["args"][0], payload=payload, catalog=catalog, visits=visits)
    field_id = node["left"]["fieldId"]
    if op == "is_missing":
        return field_state(payload, field_id) == "missing"
    if op == "is_null":
        return field_state(payload, field_id) == "null"
    query_type = catalog[field_id]["queryType"]
    configuration = catalog[field_id]["configuration"]
    left_value = _canonical_eval_value(
        _stored_value(payload, field_id),
        query_type=query_type,
        configuration=configuration,
    )
    if left_value is _MISSING_OR_NULL or left_value is _MALFORMED:
        return False
    right = node["right"]
    if "fieldId" in right:
        right_field = catalog[right["fieldId"]]
        right_value = _canonical_eval_value(
            _stored_value(payload, right["fieldId"]),
            query_type=right_field["queryType"],
            configuration=right_field["configuration"],
        )
        if right_value is _MISSING_OR_NULL or right_value is _MALFORMED:
            return False
    else:
        right_value = right["value"]
    return _compare(op, left_value, right_value, query_type=query_type)


_MISSING_OR_NULL = object()
_MALFORMED = object()


def _stored_value(payload: dict[str, Any], field_id: str) -> Any:
    state = field_state(payload, field_id)
    if state in {"missing", "null"}:
        return _MISSING_OR_NULL
    return payload[canonical_field_id(field_id)]


def _canonical_eval_value(
    value: Any,
    *,
    query_type: str,
    configuration: dict[str, Any],
) -> Any:
    if value is _MISSING_OR_NULL:
        return value
    try:
        if query_type == "datetime":
            return canonical_datetime(parse_datetime_value(value))
        if query_type == "date":
            return parse_date_value(value).isoformat()
        if query_type == "time":
            return parse_time_value(value).isoformat()
        if query_type in {"decimal", "currency", "percentage"}:
            if not isinstance(value, str):
                return _MALFORMED
            return _canonical_decimal(
                value,
                configuration=configuration,
                query_type=query_type,
            )
        if query_type in {"option", "lookup", "user"}:
            if query_type == "option":
                return canonical_option_id(value)
            return canonical_lookup_id(value)
        if query_type == MULTI_QUERY_TYPE:
            return _canonical_option_list(value)
        return value
    except ValidationError, TypeError, ValueError, InvalidOperation:
        return _MALFORMED


def _compare(op: str, left_value: Any, right_value: Any, *, query_type: str) -> bool:
    if op == "eq":
        return _values_equal(left_value, right_value, query_type=query_type)
    if op == "ne":
        return not _values_equal(left_value, right_value, query_type=query_type)
    if op == "in":
        return any(_values_equal(left_value, item, query_type=query_type) for item in right_value)
    if op == "contains":
        if query_type == MULTI_QUERY_TYPE:
            return isinstance(left_value, list) and right_value in left_value
        return isinstance(left_value, str) and right_value in left_value
    left_cmp = _ordered_value(left_value, query_type=query_type)
    right_cmp = _ordered_value(right_value, query_type=query_type)
    if op == "gt":
        return left_cmp > right_cmp
    if op == "gte":
        return left_cmp >= right_cmp
    if op == "lt":
        return left_cmp < right_cmp
    if op == "lte":
        return left_cmp <= right_cmp
    raise ValidationError({"filter": "Enter an allowlisted query operator."})


def _values_equal(left_value: Any, right_value: Any, *, query_type: str) -> bool:
    if query_type == MULTI_QUERY_TYPE:
        return list(left_value) == list(right_value)
    if query_type in {"decimal", "currency", "percentage"}:
        return Decimal(str(left_value)) == Decimal(str(right_value))
    return left_value == right_value


def _ordered_value(value: Any, *, query_type: str) -> Any:
    if query_type in {"decimal", "currency", "percentage"}:
        return Decimal(str(value))
    return value


def _node_count(node: dict[str, Any]) -> int:
    count = 1
    for child in node.get("args") or []:
        if isinstance(child, dict):
            count += _node_count(child)
    return count

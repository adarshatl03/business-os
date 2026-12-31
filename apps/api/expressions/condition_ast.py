"""Versioned typed condition documents built on the shared v1 expression AST."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError

from expressions.ast import (
    evaluate_query_ast,
    operators_for_query_type,
    parse_query_ast,
    query_type_for_field,
)

FORMAT_VERSION = 1
DOCUMENT_KEYS = frozenset({"formatVersion", "expression"})


def operators_for_condition_type(query_type: str) -> frozenset[str]:
    return operators_for_query_type(query_type)


def condition_type_for_field(field_type: str) -> str:
    try:
        return query_type_for_field(field_type)
    except ValidationError as exc:
        raise _condition_error(exc) from exc


def parse_condition_ast(
    node: Any,
    *,
    fields: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    try:
        return parse_query_ast(node, fields=fields)
    except ValidationError as exc:
        raise _condition_error(exc) from exc


def parse_condition_document(
    document: Any,
    *,
    fields: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    if not isinstance(document, dict):
        raise ValidationError({"expression": "Condition documents must be objects."})
    extra = sorted(set(document) - DOCUMENT_KEYS)
    if extra:
        raise ValidationError({"expression": "Condition documents reject unknown keys."})
    if document.get("formatVersion") != FORMAT_VERSION:
        raise ValidationError({"expression": "Condition documents require formatVersion 1."})
    if "expression" not in document:
        raise ValidationError({"expression": "Condition documents require an expression."})
    return {
        "formatVersion": FORMAT_VERSION,
        "expression": parse_condition_ast(document["expression"], fields=fields),
    }


def evaluate_condition_ast(
    node: Any,
    *,
    payload: dict[str, Any],
    fields: list[dict[str, Any]],
) -> bool:
    try:
        return evaluate_query_ast(node, payload=payload, fields=fields)
    except ValidationError as exc:
        raise _condition_error(exc) from exc


def evaluate_condition_document(
    document: Any,
    *,
    payload: dict[str, Any],
    fields: list[dict[str, Any]],
) -> bool:
    parsed = parse_condition_document(document, fields=fields)
    return evaluate_condition_ast(parsed["expression"], payload=payload, fields=fields)


def _condition_error(exc: ValidationError) -> ValidationError:
    messages: list[str] = []
    if hasattr(exc, "message_dict"):
        for value in exc.message_dict.values():
            if isinstance(value, list):
                messages.extend(str(item) for item in value)
            else:
                messages.append(str(value))
    elif getattr(exc, "messages", None):
        messages.extend(str(item) for item in exc.messages)
    else:
        messages.append(str(exc))
    rewritten = [
        message.replace("Query ", "Condition ").replace("query ", "condition ")
        for message in messages
    ]
    return ValidationError({"expression": rewritten})

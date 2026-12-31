"""Field validation rules: conditional required/read-only, visibility and defaults."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError

from expressions.condition_ast import evaluate_condition_document, parse_condition_document
from records.canonical import canonical_field_id

RULE_KINDS = frozenset({"requiredWhen", "readOnlyWhen", "constraint", "visibleWhen", "defaultWhen"})
RULE_KEYS = {
    "requiredWhen": frozenset({"kind", "condition"}),
    "readOnlyWhen": frozenset({"kind", "condition"}),
    "constraint": frozenset({"kind", "condition", "message"}),
    "visibleWhen": frozenset({"kind", "condition"}),
    "defaultWhen": frozenset({"kind", "condition", "value"}),
}
CYCLE_RULE_KINDS = frozenset({"visibleWhen", "defaultWhen"})
MAX_RULES = 20
MAX_RULE_EVALUATIONS = 2000
DEFAULT_CONSTRAINT_MESSAGE = "This value does not satisfy a field constraint."
RECURSIVE_RULE_ERROR = "Field rules cannot contain recursive references."
EVAL_CAP_ERROR = "Condition evaluation exceeded the execution cap."


class ConditionEvalBudget:
    """Bound the number of condition evaluations during one record write."""

    def __init__(self, limit: int = MAX_RULE_EVALUATIONS) -> None:
        self.remaining = limit

    def consume(self) -> None:
        self.remaining -= 1
        if self.remaining < 0:
            raise ValidationError({"data": EVAL_CAP_ERROR})


def normalize_field_validation(
    validation: Any,
    *,
    fields: list[dict[str, Any]] | None = None,
) -> list[dict[str, Any]]:
    if validation in (None, ""):
        return []
    if not isinstance(validation, list):
        raise ValidationError({"validation": "Validation must be a list."})
    if len(validation) > MAX_RULES:
        raise ValidationError({"validation": "A field cannot have more than 20 rules."})
    normalized: list[dict[str, Any]] = []
    for rule in validation:
        if not isinstance(rule, dict):
            raise ValidationError({"validation": "Validation rules must be objects."})
        kind = rule.get("kind")
        if kind not in RULE_KINDS:
            raise ValidationError({"validation": "Enter a supported validation rule kind."})
        extra = sorted(set(rule) - RULE_KEYS[kind])
        if extra:
            raise ValidationError({"validation": "Validation rules reject unknown keys."})
        try:
            parsed = parse_condition_document(rule.get("condition"), fields=fields)
        except ValidationError as exc:
            raise ValidationError({"validation": _first_error(exc)}) from exc
        item: dict[str, Any] = {"kind": kind, "condition": parsed}
        if kind == "constraint":
            message = rule.get("message", DEFAULT_CONSTRAINT_MESSAGE)
            if not isinstance(message, str) or not message.strip() or len(message) > 200:
                raise ValidationError(
                    {"validation": "Constraint messages must be 1-200 characters."}
                )
            item["message"] = message.strip()
        if kind == "defaultWhen":
            if "value" not in rule:
                raise ValidationError({"validation": "defaultWhen rules require a value."})
            item["value"] = rule["value"]
        normalized.append(item)
    return normalized


def condition_field_ids(document: Any) -> set[str]:
    return _condition_field_ids(document)


def field_catalog(definitions: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "id": field_id,
            "type": definition["type"],
            "configuration": definition.get("configuration") or {},
        }
        for field_id, definition in definitions.items()
    ]


def assert_field_rule_graph(rules_by_field: dict[str, Any]) -> None:
    graph: dict[str, set[str]] = {}
    known = set(rules_by_field)
    for field_id, rules in rules_by_field.items():
        dependencies: set[str] = set()
        if isinstance(rules, list):
            for rule in rules:
                if not isinstance(rule, dict) or rule.get("kind") not in CYCLE_RULE_KINDS:
                    continue
                dependencies.update(_condition_field_ids(rule.get("condition")))
        graph[field_id] = {
            dependency
            for dependency in dependencies
            if dependency != field_id and dependency in known
        }
    visiting: set[str] = set()
    visited: set[str] = set()

    def walk(field_id: str) -> None:
        if field_id in visited:
            return
        if field_id in visiting:
            raise ValidationError({"validation": RECURSIVE_RULE_ERROR})
        visiting.add(field_id)
        for dependency in graph.get(field_id, ()):
            walk(dependency)
        visiting.remove(field_id)
        visited.add(field_id)

    for field_id in graph:
        walk(field_id)


def assert_definition_rule_graph(definitions: dict[str, dict[str, Any]]) -> None:
    try:
        assert_field_rule_graph(
            {
                field_id: definition.get("validation") or []
                for field_id, definition in definitions.items()
            }
        )
    except ValidationError as exc:
        raise ValidationError({"data": RECURSIVE_RULE_ERROR}) from exc


def field_is_visible(
    definition: dict[str, Any],
    *,
    payload: dict[str, Any],
    catalog: list[dict[str, Any]],
    budget: ConditionEvalBudget | None = None,
) -> bool:
    rules = definition.get("validation") or []
    visible_rules = [
        rule for rule in rules if isinstance(rule, dict) and rule.get("kind") == "visibleWhen"
    ]
    if not visible_rules:
        return True
    active_budget = budget or ConditionEvalBudget()
    for rule in visible_rules:
        if not _evaluate_rule(
            rule.get("condition"),
            payload=payload,
            catalog=catalog,
            budget=active_budget,
        ):
            return False
    return True


def default_for_field(
    definition: dict[str, Any],
    *,
    payload: dict[str, Any],
    catalog: list[dict[str, Any]],
    budget: ConditionEvalBudget | None = None,
) -> Any:
    live = definition.get("live")
    rules = definition.get("validation") or []
    active_budget = budget or ConditionEvalBudget()
    for rule in rules:
        if not isinstance(rule, dict) or rule.get("kind") != "defaultWhen":
            continue
        if _evaluate_rule(
            rule.get("condition"),
            payload=payload,
            catalog=catalog,
            budget=active_budget,
        ):
            return rule.get("value")
    if live is None:
        return None
    return live.default_value


def apply_field_rules(
    *,
    definitions: dict[str, dict[str, Any]],
    payload: dict[str, Any],
    stored: dict[str, Any] | None = None,
    budget: ConditionEvalBudget | None = None,
) -> dict[str, str]:
    errors: dict[str, str] = {}
    previous = stored or {}
    catalog = field_catalog(definitions)
    active_budget = budget or ConditionEvalBudget()
    assert_definition_rule_graph(definitions)
    for field_id, definition in definitions.items():
        rules = definition.get("validation") or []
        if not isinstance(rules, list):
            continue
        for rule in rules:
            if not isinstance(rule, dict):
                continue
            kind = rule.get("kind")
            condition = rule.get("condition")
            try:
                matched = _evaluate_rule(
                    condition,
                    payload=payload,
                    catalog=catalog,
                    budget=active_budget,
                )
            except ValidationError as exc:
                if _is_cap_or_cycle(exc):
                    raise
                errors[field_id] = "A field rule could not be evaluated."
                continue
            visible = field_is_visible(
                definition,
                payload=payload,
                catalog=catalog,
                budget=active_budget,
            )
            if not visible and hidden_field_changed(
                field_id,
                payload=payload,
                previous=previous,
            ):
                errors[field_id] = "Hidden field values are retained and cannot be changed."
                break
            if not visible:
                continue
            if (
                kind == "requiredWhen"
                and matched
                and _is_blank(definition["type"], payload.get(field_id))
            ):
                errors[field_id] = "This field is required."
            elif kind == "readOnlyWhen" and matched:
                if payload.get(field_id) != previous.get(field_id):
                    errors[field_id] = "This field is read-only."
            elif kind == "constraint" and not matched:
                errors[field_id] = str(rule.get("message") or DEFAULT_CONSTRAINT_MESSAGE)
    return errors


def hidden_field_changed(
    field_id: str,
    *,
    payload: dict[str, Any],
    previous: dict[str, Any],
) -> bool:
    in_payload = field_id in payload
    in_previous = field_id in previous
    if not in_payload and not in_previous:
        return False
    if in_payload != in_previous:
        return True
    return payload.get(field_id) != previous.get(field_id)


def _evaluate_rule(
    condition: Any,
    *,
    payload: dict[str, Any],
    catalog: list[dict[str, Any]],
    budget: ConditionEvalBudget,
) -> bool:
    budget.consume()
    return evaluate_condition_document(condition, payload=payload, fields=catalog)


def _condition_field_ids(document: Any) -> set[str]:
    if not isinstance(document, dict):
        return set()
    expression = document.get("expression", document)
    if not isinstance(expression, dict):
        return set()
    return _node_field_ids(expression)


def _node_field_ids(node: dict[str, Any]) -> set[str]:
    referenced: set[str] = set()
    left = node.get("left")
    if isinstance(left, dict) and "fieldId" in left:
        try:
            referenced.add(canonical_field_id(left["fieldId"]))
        except ValidationError:
            pass
    right = node.get("right")
    if isinstance(right, dict) and "fieldId" in right:
        try:
            referenced.add(canonical_field_id(right["fieldId"]))
        except ValidationError:
            pass
    for child in node.get("args") or []:
        if isinstance(child, dict):
            referenced.update(_node_field_ids(child))
    return referenced


def _first_error(exc: ValidationError) -> str:
    if hasattr(exc, "message_dict"):
        for value in exc.message_dict.values():
            if isinstance(value, list) and value:
                return str(value[0])
            if value:
                return str(value)
    if getattr(exc, "messages", None):
        return str(exc.messages[0])
    return "Enter a valid condition."


def _is_cap_or_cycle(exc: ValidationError) -> bool:
    text = str(exc)
    return (
        EVAL_CAP_ERROR in text or RECURSIVE_RULE_ERROR in text or "maximum evaluation steps" in text
    )


def _is_blank(field_type: str, value: Any) -> bool:
    if value is None or field_id_missing(value):
        return True
    if field_type in {"text", "multiline", "email", "url", "phone"} and value == "":
        return True
    if field_type in {"checkbox_group", "multi_select"} and value == []:
        return True
    return False


def field_id_missing(value: Any) -> bool:
    return value is None

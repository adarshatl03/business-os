"""Unit and property-based tests for nested conditions, boundaries and malformed input."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from expressions.condition_ast import evaluate_condition_document, parse_condition_document

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "condition-ast.v1.json"
TEXT_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1"
INTEGER_ID = "22222222-2222-4222-8222-222222222222"
CURRENCY_ID = "33333333-3333-4333-8333-333333333333"
DATE_ID = "44444444-4444-4444-8444-444444444444"
BOOLEAN_ID = "66666666-6666-4666-8666-666666666666"
HYPOTHESIS_SETTINGS = settings(
    derandomize=True,
    max_examples=40,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)


def _document(expression: dict[str, Any]) -> dict[str, Any]:
    return {"formatVersion": 1, "expression": expression}


class ConditionUnitEdgeTests(SimpleTestCase):
    def setUp(self) -> None:
        self.fields = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))["fields"]

    def test_nested_and_or_not_logic(self) -> None:
        document = _document(
            {
                "op": "and",
                "args": [
                    {
                        "op": "or",
                        "args": [
                            {
                                "op": "eq",
                                "left": {"fieldId": TEXT_ID},
                                "right": {"type": "text", "value": "Paper"},
                            },
                            {
                                "op": "eq",
                                "left": {"fieldId": TEXT_ID},
                                "right": {"type": "text", "value": "Ink"},
                            },
                        ],
                    },
                    {
                        "op": "not",
                        "args": [
                            {
                                "op": "eq",
                                "left": {"fieldId": BOOLEAN_ID},
                                "right": {"type": "boolean", "value": True},
                            }
                        ],
                    },
                ],
            }
        )
        self.assertTrue(
            evaluate_condition_document(
                document,
                payload={TEXT_ID: "Ink", BOOLEAN_ID: False},
                fields=self.fields,
            )
        )
        self.assertFalse(
            evaluate_condition_document(
                document,
                payload={TEXT_ID: "Ink", BOOLEAN_ID: True},
                fields=self.fields,
            )
        )

    def test_null_missing_empty_and_boundary_values(self) -> None:
        equals_paper = _document(
            {
                "op": "eq",
                "left": {"fieldId": TEXT_ID},
                "right": {"type": "text", "value": "Paper"},
            }
        )
        self.assertFalse(evaluate_condition_document(equals_paper, payload={}, fields=self.fields))
        self.assertFalse(
            evaluate_condition_document(
                equals_paper,
                payload={TEXT_ID: None},
                fields=self.fields,
            )
        )
        self.assertFalse(
            evaluate_condition_document(
                equals_paper,
                payload={TEXT_ID: ""},
                fields=self.fields,
            )
        )
        self.assertTrue(
            evaluate_condition_document(
                _document({"op": "is_missing", "left": {"fieldId": TEXT_ID}}),
                payload={},
                fields=self.fields,
            )
        )
        self.assertTrue(
            evaluate_condition_document(
                _document({"op": "is_null", "left": {"fieldId": TEXT_ID}}),
                payload={TEXT_ID: None},
                fields=self.fields,
            )
        )
        self.assertTrue(
            evaluate_condition_document(
                _document(
                    {
                        "op": "eq",
                        "left": {"fieldId": INTEGER_ID},
                        "right": {"type": "integer", "value": 1},
                    }
                ),
                payload={INTEGER_ID: 1},
                fields=self.fields,
            )
        )
        self.assertTrue(
            evaluate_condition_document(
                _document(
                    {
                        "op": "eq",
                        "left": {"fieldId": INTEGER_ID},
                        "right": {"type": "integer", "value": 10000},
                    }
                ),
                payload={INTEGER_ID: 10000},
                fields=self.fields,
            )
        )
        self.assertTrue(
            evaluate_condition_document(
                _document(
                    {
                        "op": "eq",
                        "left": {"fieldId": CURRENCY_ID},
                        "right": {"type": "currency", "value": "0.0"},
                    }
                ),
                payload={CURRENCY_ID: "0.00"},
                fields=self.fields,
            )
        )
        self.assertTrue(
            evaluate_condition_document(
                _document(
                    {
                        "op": "gte",
                        "left": {"fieldId": DATE_ID},
                        "right": {"type": "date", "value": "2027-01-15"},
                    }
                ),
                payload={DATE_ID: "2027-01-15"},
                fields=self.fields,
            )
        )
        self.assertFalse(
            evaluate_condition_document(
                equals_paper,
                payload={TEXT_ID: 12},
                fields=self.fields,
            )
        )

    def test_malformed_documents_are_rejected(self) -> None:
        malformed = [
            None,
            "payload.title == 'Paper'",
            {"formatVersion": 1},
            {"formatVersion": 2, "expression": {"op": "is_missing", "left": {"fieldId": TEXT_ID}}},
            {
                "formatVersion": 1,
                "expression": {
                    "op": "regex",
                    "left": {"fieldId": TEXT_ID},
                    "right": {"type": "text", "value": ".*"},
                },
            },
            {
                "formatVersion": 1,
                "expression": {
                    "op": "eq",
                    "left": {"fieldId": INTEGER_ID},
                    "right": {"type": "text", "value": "1"},
                },
            },
        ]
        for document in malformed:
            with self.subTest(document=document):
                with self.assertRaises(ValidationError):
                    parse_condition_document(document, fields=self.fields)


def _text_predicate() -> st.SearchStrategy[dict[str, Any]]:
    return st.builds(
        lambda value: {
            "op": "eq",
            "left": {"fieldId": TEXT_ID},
            "right": {"type": "text", "value": value},
        },
        st.sampled_from(["Paper", "Ink", "Bond"]),
    )


def _integer_predicate() -> st.SearchStrategy[dict[str, Any]]:
    return st.builds(
        lambda value: {
            "op": "gte",
            "left": {"fieldId": INTEGER_ID},
            "right": {"type": "integer", "value": value},
        },
        st.integers(min_value=1, max_value=10000),
    )


def _boolean_predicate() -> st.SearchStrategy[dict[str, Any]]:
    return st.just({"op": "is_null", "left": {"fieldId": BOOLEAN_ID}}) | st.just(
        {"op": "is_missing", "left": {"fieldId": BOOLEAN_ID}}
    )


def _predicate() -> st.SearchStrategy[dict[str, Any]]:
    return st.one_of(_text_predicate(), _integer_predicate(), _boolean_predicate())


def _expression(depth: int = 3) -> st.SearchStrategy[dict[str, Any]]:
    if depth <= 1:
        return _predicate()
    nested = _expression(depth - 1)
    return st.one_of(
        _predicate(),
        st.builds(lambda child: {"op": "not", "args": [child]}, nested),
        st.builds(
            lambda left, right: {"op": "and", "args": [left, right]},
            nested,
            nested,
        ),
        st.builds(
            lambda left, right: {"op": "or", "args": [left, right]},
            nested,
            nested,
        ),
    )


class ConditionPropertyTests(SimpleTestCase):
    def setUp(self) -> None:
        self.fields = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))["fields"]

    @HYPOTHESIS_SETTINGS
    @given(expression=_expression(), title=st.sampled_from(["Paper", "Ink", "Bond", ""]))
    def test_generated_expressions_parse_and_evaluate(
        self,
        expression: dict[str, Any],
        title: str,
    ) -> None:
        document = _document(expression)
        parsed = parse_condition_document(document, fields=self.fields)
        self.assertEqual(parsed["formatVersion"], 1)
        result = evaluate_condition_document(
            document,
            payload={TEXT_ID: title, INTEGER_ID: 50, BOOLEAN_ID: False},
            fields=self.fields,
        )
        self.assertIsInstance(result, bool)

    @HYPOTHESIS_SETTINGS
    @given(expression=_expression())
    def test_double_negation_matches_original(self, expression: dict[str, Any]) -> None:
        payload = {TEXT_ID: "Paper", INTEGER_ID: 50, BOOLEAN_ID: None}
        original = evaluate_condition_document(
            _document(expression),
            payload=payload,
            fields=self.fields,
        )
        negated = evaluate_condition_document(
            _document({"op": "not", "args": [{"op": "not", "args": [expression]}]}),
            payload=payload,
            fields=self.fields,
        )
        self.assertEqual(original, negated)

    @HYPOTHESIS_SETTINGS
    @given(value=st.sampled_from(["Paper", "Ink"]))
    def test_null_and_missing_comparisons_stay_false(self, value: str) -> None:
        document = _document(
            {
                "op": "eq",
                "left": {"fieldId": TEXT_ID},
                "right": {"type": "text", "value": value},
            }
        )
        self.assertFalse(evaluate_condition_document(document, payload={}, fields=self.fields))
        self.assertFalse(
            evaluate_condition_document(
                document,
                payload={TEXT_ID: None},
                fields=self.fields,
            )
        )

    @HYPOTHESIS_SETTINGS
    @given(
        junk=st.one_of(
            st.none(),
            st.text(max_size=20),
            st.integers(),
            st.lists(st.integers(), max_size=3),
            st.dictionaries(st.text(max_size=8), st.integers(), max_size=3),
        )
    )
    def test_malformed_inputs_fail_safely(self, junk: Any) -> None:
        with self.assertRaises(ValidationError):
            parse_condition_document(junk, fields=self.fields)
        with self.assertRaises(ValidationError):
            parse_condition_document(
                {"formatVersion": 1, "expression": junk},
                fields=self.fields,
            )

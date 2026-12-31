import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from records.query_ast import (
    evaluate_query_ast,
    operators_for_query_type,
    parse_query_ast,
    query_type_for_field,
)

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "query-ast.v1.json"


class QueryAstFixtureTests(SimpleTestCase):
    def setUp(self) -> None:
        self.fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.fields = self.fixture["fields"]

    def test_operator_allowlist_matches_shared_fixture(self) -> None:
        self.assertEqual(self.fixture["formatVersion"], 1)
        for field in self.fields:
            query_type = query_type_for_field(field["type"])
            self.assertEqual(
                sorted(operators_for_query_type(query_type)),
                sorted(self.fixture["operatorsByQueryType"][query_type]),
            )
        self.assertEqual(
            sorted(operators_for_query_type("null_only")),
            ["is_missing", "is_null"],
        )

    def test_shared_fixture_valid_asts_are_canonical(self) -> None:
        for case in self.fixture["validAsts"]:
            with self.subTest(name=case["name"]):
                parsed = parse_query_ast(case["input"], fields=self.fields)
                if "canonical" in case:
                    self.assertEqual(parsed, case["canonical"])

    def test_shared_fixture_invalid_asts_are_rejected(self) -> None:
        for case in self.fixture["invalidAsts"]:
            with self.subTest(name=case["name"]):
                with self.assertRaises(ValidationError):
                    parse_query_ast(case["input"], fields=self.fields)

    def test_and_or_nesting_is_explicit_and_not_flattened(self) -> None:
        nested_and = parse_query_ast(self.fixture["validAsts"][0]["input"], fields=self.fields)
        self.assertEqual(nested_and["op"], "and")
        self.assertEqual(nested_and["args"][1]["op"], "or")
        for case in self.fixture["evaluations"]:
            with self.subTest(name=case["name"]):
                self.assertEqual(
                    evaluate_query_ast(
                        case["ast"],
                        payload=case["payload"],
                        fields=self.fields,
                    ),
                    case["result"],
                )

    def test_structure_only_parse_still_rejects_unknown_operators(self) -> None:
        with self.assertRaises(ValidationError):
            parse_query_ast(
                {
                    "op": "regex",
                    "left": {"fieldId": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1"},
                    "right": {"type": "text", "value": "Paper"},
                }
            )
        parsed = parse_query_ast(
            {
                "op": "eq",
                "left": {"fieldId": "15151515-1515-4151-8151-151515151515"},
                "right": {"type": "text", "value": "Paper"},
            }
        )
        self.assertEqual(parsed["left"]["fieldId"], "15151515-1515-4151-8151-151515151515")

    def test_product_depth_and_node_caps_are_rejected(self) -> None:
        nested: dict = {
            "op": "eq",
            "left": {"fieldId": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1"},
            "right": {"type": "text", "value": "Paper"},
        }
        for _ in range(10):
            nested = {"op": "not", "args": [nested]}
        with self.assertRaises(ValidationError):
            parse_query_ast(nested, fields=self.fields)
        wide = {
            "op": "or",
            "args": [
                {
                    "op": "eq",
                    "left": {"fieldId": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1"},
                    "right": {"type": "text", "value": f"Paper {index}"},
                }
                for index in range(100)
            ],
        }
        with self.assertRaises(ValidationError):
            parse_query_ast(wide, fields=self.fields)

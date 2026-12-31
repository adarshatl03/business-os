import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from expressions.condition_ast import (
    FORMAT_VERSION,
    condition_type_for_field,
    evaluate_condition_document,
    operators_for_condition_type,
    parse_condition_ast,
    parse_condition_document,
)

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "condition-ast.v1.json"
QUERY_FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "query-ast.v1.json"


class ConditionAstFixtureTests(SimpleTestCase):
    def setUp(self) -> None:
        self.fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.query_fixture = json.loads(QUERY_FIXTURE_PATH.read_text(encoding="utf-8"))
        self.fields = self.fixture["fields"]

    def test_condition_contract_matches_shared_query_ast(self) -> None:
        self.assertEqual(self.fixture["formatVersion"], FORMAT_VERSION)
        self.assertEqual(self.fixture["sharedAst"], "query-ast.v1.json")
        self.assertEqual(self.fields, self.query_fixture["fields"])
        self.assertEqual(
            self.fixture["operatorsByQueryType"],
            self.query_fixture["operatorsByQueryType"],
        )
        for field in self.fields:
            query_type = condition_type_for_field(field["type"])
            self.assertEqual(
                sorted(operators_for_condition_type(query_type)),
                sorted(self.fixture["operatorsByQueryType"][query_type]),
            )

    def test_valid_documents_are_canonical(self) -> None:
        for case in self.fixture["validDocuments"]:
            with self.subTest(name=case["name"]):
                parsed = parse_condition_document(case["input"], fields=self.fields)
                self.assertEqual(parsed, case["canonical"])

    def test_invalid_documents_are_rejected(self) -> None:
        for case in self.fixture["invalidDocuments"]:
            with self.subTest(name=case["name"]):
                with self.assertRaises(ValidationError) as raised:
                    parse_condition_document(case["input"], fields=self.fields)
                self.assertIn("expression", raised.exception.message_dict)

    def test_shared_valid_and_invalid_asts_match_query_language(self) -> None:
        for case in self.fixture["validAsts"]:
            with self.subTest(name=case["name"]):
                parsed = parse_condition_ast(case["input"], fields=self.fields)
                if "canonical" in case:
                    self.assertEqual(parsed, case["canonical"])
        for case in self.fixture["invalidAsts"]:
            with self.subTest(name=case["name"]):
                with self.assertRaises(ValidationError):
                    parse_condition_ast(case["input"], fields=self.fields)

    def test_document_evaluations_match_fixture(self) -> None:
        for case in self.fixture["evaluations"]:
            with self.subTest(name=case["name"]):
                self.assertEqual(
                    evaluate_condition_document(
                        case["document"],
                        payload=case["payload"],
                        fields=self.fields,
                    ),
                    case["result"],
                )

    def test_unknown_operator_uses_condition_error_key(self) -> None:
        with self.assertRaises(ValidationError) as raised:
            parse_condition_ast(
                {
                    "op": "regex",
                    "left": {"fieldId": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1"},
                    "right": {"type": "text", "value": "Paper"},
                }
            )
        self.assertEqual(
            raised.exception.message_dict["expression"],
            ["Enter an allowlisted condition operator."],
        )

    def test_in_lists_are_capped(self) -> None:
        with self.assertRaises(ValidationError) as raised:
            parse_condition_ast(
                {
                    "op": "in",
                    "left": {"fieldId": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1"},
                    "right": {
                        "type": "text",
                        "value": [f"value-{index}" for index in range(51)],
                    },
                },
                fields=self.fields,
            )
        self.assertEqual(
            raised.exception.message_dict["expression"],
            ["in lists accept at most 50 values."],
        )

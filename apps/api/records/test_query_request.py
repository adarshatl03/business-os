import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from records.query_request import validate_query_request

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "query-request.v1.json"


class QueryRequestFixtureTests(SimpleTestCase):
    def setUp(self) -> None:
        self.fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.fields = self.fixture["fields"]

    def test_shared_fixture_valid_requests_are_canonical(self) -> None:
        self.assertEqual(self.fixture["formatVersion"], 1)
        for case in self.fixture["validRequests"]:
            with self.subTest(name=case["name"]):
                self.assertEqual(
                    validate_query_request(case["input"], fields=self.fields),
                    case["canonical"],
                )

    def test_shared_fixture_invalid_requests_are_rejected(self) -> None:
        for case in self.fixture["invalidRequests"]:
            with self.subTest(name=case["name"]):
                with self.assertRaises(ValidationError):
                    validate_query_request(case["input"], fields=self.fields)

    def test_in_list_over_fifty_values_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            validate_query_request(
                {
                    "filter": {
                        "op": "in",
                        "left": {"fieldId": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaa1"},
                        "right": {
                            "type": "text",
                            "value": [f"value-{index}" for index in range(51)],
                        },
                    }
                },
                fields=self.fields,
            )

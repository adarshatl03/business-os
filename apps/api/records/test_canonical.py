import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from records.canonical import canonicalize_record_payload, field_state

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "record-payload.v1.json"


class RecordPayloadFixtureTests(SimpleTestCase):
    def setUp(self) -> None:
        self.fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    def test_shared_fixture_canonical_payloads_and_states(self) -> None:
        fields = self.fixture["fields"]
        text_id = fields[0]["id"]
        missing_payload = canonicalize_record_payload(fields=fields, payload={})
        self.assertEqual(field_state(missing_payload, text_id), "missing")
        self.assertNotIn(text_id, missing_payload)

        for case in self.fixture["validPayloads"]:
            with self.subTest(name=case["name"]):
                canonical = canonicalize_record_payload(fields=fields, payload=case["input"])
                self.assertEqual(canonical, case["canonical"])

        null_case = next(
            case
            for case in self.fixture["validPayloads"]
            if case["name"] == "null-and-empty-are-distinct"
        )
        canonical = canonicalize_record_payload(fields=fields, payload=null_case["input"])
        self.assertEqual(field_state(canonical, text_id), "value")
        self.assertEqual(canonical[text_id], "")
        self.assertEqual(field_state(canonical, fields[2]["id"]), "null")
        self.assertEqual(canonical[fields[6]["id"]], [])
        self.assertNotEqual(canonical[text_id], None)
        self.assertNotIn(fields[1]["id"], canonical)

    def test_shared_fixture_invalid_payloads_are_rejected(self) -> None:
        fields = self.fixture["fields"]
        for case in self.fixture["invalidPayloads"]:
            with self.subTest(name=case["name"]):
                with self.assertRaises(ValidationError):
                    canonicalize_record_payload(fields=fields, payload=case["input"])

import json
from pathlib import Path

from django.test import SimpleTestCase

from records.import_policy import IMPORT_POLICY, import_policy_document

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "import-policy.v1.json"


class ImportPolicyFixtureTests(SimpleTestCase):
    def test_pilot_policy_is_create_only_all_or_nothing(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fixture, IMPORT_POLICY)
        policy = import_policy_document()
        self.assertEqual(policy["writeMode"], "create")
        self.assertFalse(policy["upsert"])
        self.assertIsNone(policy["matchingKey"])
        self.assertEqual(policy["uniqueCollision"], "reject")
        self.assertEqual(policy["atomicity"], "all_or_nothing")
        self.assertFalse(policy["partialMode"])
        self.assertEqual(policy["commitIdempotency"], "required")

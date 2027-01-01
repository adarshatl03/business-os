import json
from pathlib import Path
from uuid import UUID

from django.test import SimpleTestCase

from applications.preview import _synthetic_sample
from entities.models import EntityField, EntityFieldOption

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "form-synthetic-samples.v1.json"


class FormSyntheticSampleFixtureTests(SimpleTestCase):
    def test_shared_fixture_matches_application_preview_samples(self) -> None:
        payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(payload["formatVersion"], 1)
        for item in payload["cases"]:
            with self.subTest(item["id"]):
                field = EntityField(
                    field_type=item["fieldType"],
                    configuration=item["configuration"],
                )
                options = [
                    EntityFieldOption(id=UUID(option["id"]), label=option["label"])
                    for option in item["options"]
                ]
                self.assertEqual(_synthetic_sample(field, options), item["sampleValue"])

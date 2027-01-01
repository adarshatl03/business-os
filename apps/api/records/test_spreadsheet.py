import json
from pathlib import Path

from django.test import SimpleTestCase

from records.spreadsheet import neutralize_spreadsheet_cell

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "spreadsheet-cells.v1.json"


class SpreadsheetCellTests(SimpleTestCase):
    def test_shared_fixture_neutralizes_formula_prefixes(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fixture["formatVersion"], 1)
        self.assertEqual(fixture["dangerousPrefixes"], ["=", "+", "-", "@", "\t", "\r"])
        for item in fixture["cases"]:
            self.assertEqual(
                neutralize_spreadsheet_cell(
                    item["value"],
                    preserve_numeric=item["preserveNumeric"],
                ),
                item["expected"],
            )

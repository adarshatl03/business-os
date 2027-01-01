import json
from pathlib import Path
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase

from forms.selection import (
    empty_form_selection,
    parse_form_selection,
    resolve_selected_form_id,
)

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "form-selection.v1.json"


class FormSelectionFixtureTests(SimpleTestCase):
    def test_shared_fixture_matches_the_selection_contract(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        parsed = parse_form_selection(fixture["valid"])
        self.assertEqual(parsed["actions"]["create"], "55555555-5555-4555-8555-555555555555")
        self.assertIsNone(parsed["actions"]["view"])
        self.assertEqual(parsed["views"][0]["viewId"], "77777777-7777-4777-8777-777777777777")
        for item in fixture["invalid"]:
            with self.assertRaises(ValidationError):
                parse_form_selection(item["document"])

    def test_empty_selection_and_action_resolution(self) -> None:
        empty = parse_form_selection({})
        self.assertEqual(empty, empty_form_selection())
        form_id = uuid4()
        view_id = uuid4()
        selection = parse_form_selection(
            {
                "formatVersion": 1,
                "actions": {"create": str(form_id), "edit": None, "view": str(form_id)},
                "views": [{"viewId": str(view_id), "formId": str(form_id)}],
            }
        )
        self.assertEqual(resolve_selected_form_id(selection, mode="create"), form_id)
        self.assertEqual(
            resolve_selected_form_id(selection, mode="view", view_id=view_id),
            form_id,
        )
        with self.assertRaises(ValidationError):
            resolve_selected_form_id(selection, mode="edit")
        self.assertEqual(
            resolve_selected_form_id(selection, mode="create", view_id=uuid4()),
            form_id,
        )


class FormSelectionPersistenceTests(TestCase):
    def test_parse_rejects_unsupported_format(self) -> None:
        with self.assertRaises(ValidationError):
            parse_form_selection(
                {
                    "formatVersion": 2,
                    "actions": {"create": None, "edit": None, "view": None},
                    "views": [],
                }
            )

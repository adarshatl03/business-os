import json
from pathlib import Path
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from applications.models import Application
from entities.choice_fields import (
    validate_boolean_field_definition,
    validate_boolean_value,
    validate_choice_field_definition,
    validate_choice_value,
)
from entities.models import Entity, EntityField, EntityFieldOption
from identity.models import User
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "choice-field-family.v1.json"


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class ChoiceFieldFixtureTests(SimpleTestCase):
    def setUp(self) -> None:
        self.fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    def test_shared_fixture_definitions_and_boolean_values(self) -> None:
        for definition in self.fixture["definitions"]:
            if definition["type"] == "boolean":
                validate_boolean_field_definition(
                    configuration=definition["configuration"],
                    default_value=definition["defaultValue"],
                    required=definition["required"],
                )
            else:
                validate_choice_field_definition(
                    field_type=definition["type"],
                    field=None,
                    configuration=definition["configuration"],
                    default_value=definition["defaultValue"],
                    required=definition["required"],
                )
        for definition in self.fixture["invalidDefinitions"]:
            with self.assertRaises(ValidationError):
                if definition["type"] == "boolean":
                    validate_boolean_field_definition(
                        configuration=definition["configuration"],
                        default_value=definition["defaultValue"],
                        required=definition["required"],
                    )
                else:
                    validate_choice_field_definition(
                        field_type=definition["type"],
                        field=None,
                        configuration=definition["configuration"],
                        default_value=definition["defaultValue"],
                        required=definition["required"],
                    )
        for case in self.fixture["values"]:
            if case["type"] == "boolean":
                if case["valid"]:
                    self.assertEqual(
                        validate_boolean_value(value=case["value"]),
                        case["canonical"],
                    )
                else:
                    with self.assertRaises(ValidationError):
                        validate_boolean_value(value=case["value"])
            elif case["valid"]:
                self.assertEqual(
                    validate_choice_value(
                        field_type=case["type"],
                        field=None,
                        value=case["value"],
                    ),
                    case["canonical"],
                )
            else:
                with self.assertRaises(ValidationError):
                    validate_choice_value(
                        field_type=case["type"],
                        field=None,
                        value=case["value"],
                    )


class ChoiceFieldModelTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("choice-field-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Choice Field Org",
            slug="choice-field-org",
        )
        bind_tenant(self.organization)
        workspace = Workspace.objects.get(organization=self.organization, is_default=True)
        application = Application.objects.create(
            organization=self.organization,
            workspace=workspace,
            name="Requests",
            slug="requests",
        )
        self.entity = Entity.objects.create(
            organization=self.organization,
            application=application,
            name="Request",
            alias="request",
        )

    def _choice_field(self, field_type: str, alias: str) -> EntityField:
        return EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias=alias,
            label=alias.replace("-", " ").title(),
            field_type=field_type,
        )

    def test_option_ids_stay_stable_when_labels_change(self) -> None:
        field = self._choice_field(EntityField.FieldType.DROPDOWN, "department")
        option = EntityFieldOption.objects.create(
            organization=self.organization,
            field=field,
            label="Operations",
            sort_order=0,
        )
        original_id = option.id
        option.label = "Ops"
        option.save()
        option.refresh_from_db()
        self.assertEqual(option.id, original_id)
        self.assertEqual(option.label, "Ops")
        canonical = validate_choice_value(
            field_type="dropdown",
            field=field,
            value=str(original_id).upper(),
        )
        self.assertEqual(canonical, str(original_id))

    def test_archived_option_ids_are_not_accepted_for_new_values(self) -> None:
        field = self._choice_field(EntityField.FieldType.RADIO, "priority")
        option = EntityFieldOption.objects.create(
            organization=self.organization,
            field=field,
            label="High",
            sort_order=0,
        )
        option.status = EntityFieldOption.Status.ARCHIVED
        option.save()
        with self.assertRaises(ValidationError):
            validate_choice_value(
                field_type="radio",
                field=field,
                value=str(option.id),
            )
        self.assertEqual(
            validate_choice_value(
                field_type="radio",
                field=field,
                value=str(option.id),
                previous=str(option.id),
            ),
            str(option.id),
        )
        with self.assertRaises(ValidationError):
            EntityFieldOption.objects.create(
                organization=self.organization,
                field=field,
                label="High",
                sort_order=1,
            )

    def test_multi_select_and_boolean_reject_invalid_values(self) -> None:
        field = self._choice_field(EntityField.FieldType.MULTI_SELECT, "tags")
        first = EntityFieldOption.objects.create(
            organization=self.organization,
            field=field,
            label="Urgent",
            sort_order=0,
        )
        second = EntityFieldOption.objects.create(
            organization=self.organization,
            field=field,
            label="Remote",
            sort_order=1,
        )
        canonical = validate_choice_value(
            field_type="multi_select",
            field=field,
            value=[str(first.id), str(second.id)],
        )
        self.assertEqual(canonical, [str(first.id), str(second.id)])
        with self.assertRaises(ValidationError):
            validate_choice_value(
                field_type="multi_select",
                field=field,
                value=[str(first.id), str(first.id)],
            )
        with self.assertRaises(ValidationError):
            validate_choice_value(
                field_type="dropdown",
                field=field,
                value="Urgent",
            )
        boolean_field = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="confirmed",
            label="Confirmed",
            field_type=EntityField.FieldType.BOOLEAN,
            default_value=False,
        )
        boolean_field.refresh_from_db()
        self.assertEqual(boolean_field.configuration, {})
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="flagged",
                label="Flagged",
                field_type=EntityField.FieldType.BOOLEAN,
                default_value=1,
            )
        with self.assertRaises(ValidationError):
            EntityFieldOption.objects.create(
                organization=self.organization,
                field=boolean_field,
                label="Yes",
                sort_order=0,
            )
        with self.assertRaises(ValidationError):
            validate_choice_value(
                field_type="dropdown",
                field=field,
                value=str(uuid4()),
            )

import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from applications.models import Application
from entities.date_fields import (
    display_datetime_in_timezone,
    normalize_date_configuration,
    validate_date_family_value,
    validate_date_field_definition,
)
from entities.models import Entity, EntityField
from identity.models import User
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "date-field-family.v1.json"


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class DateFieldFixtureTests(SimpleTestCase):
    def setUp(self) -> None:
        self.fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    def test_shared_fixture_definitions_values_and_display(self) -> None:
        for definition in self.fixture["definitions"]:
            validate_date_field_definition(
                field_type=definition["type"],
                configuration=definition["configuration"],
                default_value=definition["defaultValue"],
                required=definition["required"],
            )
        for definition in self.fixture["invalidDefinitions"]:
            with self.assertRaises(ValidationError):
                validate_date_field_definition(
                    field_type=definition["type"],
                    configuration=definition["configuration"],
                    default_value=definition["defaultValue"],
                    required=definition["required"],
                )
        for case in self.fixture["values"]:
            configuration = normalize_date_configuration(case["type"], {})
            if case["valid"]:
                canonical = validate_date_family_value(
                    field_type=case["type"],
                    configuration=configuration,
                    value=case["value"],
                )
                self.assertEqual(canonical, case["canonical"])
            else:
                with self.assertRaises(ValidationError):
                    validate_date_family_value(
                        field_type=case["type"],
                        configuration=configuration,
                        value=case["value"],
                    )
        display = self.fixture["display"][0]
        self.assertEqual(
            display_datetime_in_timezone(display["value"], display["timezone"]),
            display["local"],
        )
        self.assertEqual(
            validate_date_family_value(
                field_type="date",
                configuration={},
                value="2027-01-15",
            ),
            "2027-01-15",
        )


class DateFieldModelTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("date-field-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Date Field Org",
            slug="date-field-org",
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

    def test_date_family_fields_persist_empty_configuration(self) -> None:
        field = EntityField(
            organization=self.organization,
            entity=self.entity,
            alias="required-date",
            label="Required date",
            field_type=EntityField.FieldType.DATE,
            required=True,
            default_value="2027-01-15",
        )
        field.full_clean()
        field.save()
        field.refresh_from_db()
        self.assertEqual(field.configuration, {})
        self.assertEqual(field.default_value, "2027-01-15")

    def test_invalid_date_configuration_and_defaults_are_rejected(self) -> None:
        bad_date = EntityField(
            organization=self.organization,
            entity=self.entity,
            alias="required-date",
            label="Required date",
            field_type=EntityField.FieldType.DATE,
            configuration={"minDate": "2027-13-01"},
        )
        with self.assertRaises(ValidationError):
            bad_date.full_clean()
        naive_default = EntityField(
            organization=self.organization,
            entity=self.entity,
            alias="submitted-at",
            label="Submitted at",
            field_type=EntityField.FieldType.DATETIME,
            default_value="2027-01-15T10:30:00",
        )
        with self.assertRaises(ValidationError):
            naive_default.full_clean()

    def test_save_enforces_date_rules_and_rejects_uncast_values(self) -> None:
        persisted = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="opens-at",
            label="Opens at",
            field_type=EntityField.FieldType.TIME,
            default_value="09:00:00",
        )
        persisted.refresh_from_db()
        self.assertEqual(persisted.configuration, {})
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="required-date",
                label="Required date",
                field_type=EntityField.FieldType.DATE,
                default_value="15/01/2027",
            )
        with self.assertRaises(ValidationError):
            validate_date_family_value(
                field_type="date",
                configuration={},
                value=None,
                required=True,
            )
        canonical = validate_date_family_value(
            field_type="datetime",
            configuration={},
            value="2027-01-15T10:00:00+05:30",
        )
        self.assertEqual(canonical, "2027-01-15T04:30:00Z")
        self.organization.timezone = "Asia/Kolkata"
        self.organization.save(update_fields=["timezone"])
        self.assertEqual(
            display_datetime_in_timezone("2027-01-15T00:00:00Z", self.organization.timezone),
            "2027-01-15T05:30:00+05:30",
        )
        self.assertEqual(
            validate_date_family_value(
                field_type="date",
                configuration={},
                value="2027-01-15",
            ),
            "2027-01-15",
        )

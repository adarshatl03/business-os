import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField
from entities.numeric_fields import (
    calculate_decimal,
    normalize_numeric_configuration,
    validate_numeric_field_definition,
    validate_numeric_value,
)
from identity.models import User
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "numeric-field-family.v1.json"


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class NumericFieldFixtureTests(SimpleTestCase):
    def setUp(self) -> None:
        self.fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    def test_shared_fixture_definitions_and_values(self) -> None:
        for definition in self.fixture["definitions"]:
            normalized = validate_numeric_field_definition(
                field_type=definition["type"],
                configuration=definition["configuration"],
                default_value=definition["defaultValue"],
                required=definition["required"],
            )
            if definition["type"] != "integer":
                self.assertEqual(normalized["scale"], definition["configuration"]["scale"])
        for definition in self.fixture["invalidDefinitions"]:
            with self.assertRaises(ValidationError):
                validate_numeric_field_definition(
                    field_type=definition["type"],
                    configuration=definition["configuration"],
                    default_value=definition["defaultValue"],
                    required=definition["required"],
                )
        for case in self.fixture["values"]:
            configuration = normalize_numeric_configuration(case["type"], {})
            if case["valid"]:
                canonical = validate_numeric_value(
                    field_type=case["type"],
                    configuration=configuration,
                    value=case["value"],
                )
                self.assertEqual(canonical, case["canonical"])
            else:
                with self.assertRaises(ValidationError):
                    validate_numeric_value(
                        field_type=case["type"],
                        configuration=configuration,
                        value=case["value"],
                    )
        for case in self.fixture["calculations"]:
            configuration = normalize_numeric_configuration(case["type"], {})
            if case["valid"]:
                canonical = calculate_decimal(
                    field_type=case["type"],
                    configuration=configuration,
                    operator=case["operator"],
                    left=case["left"],
                    right=case["right"],
                )
                self.assertEqual(canonical, case["canonical"])
            else:
                with self.assertRaises(ValidationError):
                    calculate_decimal(
                        field_type=case["type"],
                        configuration=configuration,
                        operator=case["operator"],
                        left=case["left"],
                        right=case["right"],
                    )


class NumericFieldModelTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("numeric-field-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Numeric Field Org",
            slug="numeric-field-org",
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

    def test_numeric_family_fields_persist_normalized_configuration(self) -> None:
        field = EntityField(
            organization=self.organization,
            entity=self.entity,
            alias="amount",
            label="Amount",
            field_type=EntityField.FieldType.CURRENCY,
            required=True,
            default_value="60000",
        )
        field.full_clean()
        field.save()
        field.refresh_from_db()
        self.assertEqual(
            field.configuration,
            {"precision": 18, "scale": 2, "currency": "INR"},
        )
        self.assertEqual(field.default_value, "60000")

    def test_invalid_numeric_configuration_and_defaults_are_rejected(self) -> None:
        bad_scale = EntityField(
            organization=self.organization,
            entity=self.entity,
            alias="amount",
            label="Amount",
            field_type=EntityField.FieldType.CURRENCY,
            configuration={"scale": 5, "precision": 4},
        )
        with self.assertRaises(ValidationError):
            bad_scale.full_clean()
        numeric_default = EntityField(
            organization=self.organization,
            entity=self.entity,
            alias="rate",
            label="Rate",
            field_type=EntityField.FieldType.PERCENTAGE,
            default_value=18,
        )
        with self.assertRaises(ValidationError):
            numeric_default.full_clean()
        integer_string = EntityField(
            organization=self.organization,
            entity=self.entity,
            alias="quantity",
            label="Quantity",
            field_type=EntityField.FieldType.INTEGER,
            default_value="5",
        )
        with self.assertRaises(ValidationError):
            integer_string.full_clean()

    def test_save_enforces_numeric_rules_and_rejects_uncast_values(self) -> None:
        persisted = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="quantity",
            label="Quantity",
            field_type=EntityField.FieldType.INTEGER,
            configuration={"minValue": 1},
            default_value=1,
        )
        persisted.refresh_from_db()
        self.assertEqual(persisted.configuration, {"minValue": 1})
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="amount",
                label="Amount",
                field_type=EntityField.FieldType.CURRENCY,
                configuration={"currency": "inr"},
            )
        configuration = normalize_numeric_configuration("decimal", {})
        with self.assertRaises(ValidationError):
            validate_numeric_value(
                field_type="decimal",
                configuration=configuration,
                value=12.5,
            )
        with self.assertRaises(ValidationError):
            validate_numeric_value(
                field_type="integer",
                configuration=normalize_numeric_configuration("integer", {}),
                value=None,
                required=True,
            )
        padded = validate_numeric_value(
            field_type="currency",
            configuration=normalize_numeric_configuration("currency", {}),
            value="50000.00",
        )
        self.assertEqual(padded, "50000.00")

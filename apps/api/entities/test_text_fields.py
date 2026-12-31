import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField
from entities.text_fields import (
    normalize_text_configuration,
    validate_text_field_definition,
    validate_text_value,
)
from identity.models import User
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "text-field-family.v1.json"


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class TextFieldFixtureTests(SimpleTestCase):
    def setUp(self) -> None:
        self.fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    def test_shared_fixture_definitions_and_values(self) -> None:
        for definition in self.fixture["definitions"]:
            normalized = validate_text_field_definition(
                field_type=definition["type"],
                configuration=definition["configuration"],
                default_value=definition["defaultValue"],
                required=definition["required"],
            )
            self.assertEqual(normalized["maxLength"], definition["configuration"]["maxLength"])
        for definition in self.fixture["invalidDefinitions"]:
            with self.assertRaises(ValidationError):
                validate_text_field_definition(
                    field_type=definition["type"],
                    configuration=definition["configuration"],
                    default_value=definition["defaultValue"],
                    required=definition["required"],
                )
        for case in self.fixture["values"]:
            configuration = normalize_text_configuration(
                case["type"],
                case.get("configuration") or {},
            )
            if case["valid"]:
                canonical = validate_text_value(
                    field_type=case["type"],
                    configuration=configuration,
                    value=case["value"],
                )
                self.assertEqual(canonical, case["canonical"])
            else:
                with self.assertRaises(ValidationError):
                    validate_text_value(
                        field_type=case["type"],
                        configuration=configuration,
                        value=case["value"],
                    )


class TextFieldModelTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("text-field-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Text Field Org",
            slug="text-field-org",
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

    def test_text_family_fields_persist_normalized_configuration(self) -> None:
        field = EntityField(
            organization=self.organization,
            entity=self.entity,
            alias="item-name",
            label="Item name",
            field_type=EntityField.FieldType.TEXT,
            required=True,
            default_value="Paper",
        )
        field.full_clean()
        field.save()
        field.refresh_from_db()
        self.assertEqual(
            field.configuration,
            {"minLength": 0, "maxLength": 200, "trim": True},
        )

    def test_invalid_text_configuration_and_defaults_are_rejected(self) -> None:
        too_long = EntityField(
            organization=self.organization,
            entity=self.entity,
            alias="item-name",
            label="Item name",
            field_type=EntityField.FieldType.TEXT,
            configuration={"maxLength": 501},
        )
        with self.assertRaises(ValidationError):
            too_long.full_clean()
        bad_default = EntityField(
            organization=self.organization,
            entity=self.entity,
            alias="contact-email",
            label="Contact email",
            field_type=EntityField.FieldType.EMAIL,
            default_value="not-an-email",
        )
        with self.assertRaises(ValidationError):
            bad_default.full_clean()
        multiline_unique = EntityField(
            organization=self.organization,
            entity=self.entity,
            alias="notes",
            label="Notes",
            field_type=EntityField.FieldType.MULTILINE,
            unique=True,
        )
        with self.assertRaises(ValidationError):
            multiline_unique.full_clean()

    def test_save_enforces_text_rules_and_rejects_uncast_values(self) -> None:
        persisted = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="phone-number",
            label="Phone number",
            field_type=EntityField.FieldType.PHONE,
            default_value="+91 98765 43210",
        )
        persisted.refresh_from_db()
        self.assertEqual(
            persisted.configuration,
            {"minLength": 0, "maxLength": 32, "trim": True},
        )
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="website",
                label="Website",
                field_type=EntityField.FieldType.URL,
                configuration={"maxLength": 2049},
            )
        with self.assertRaises(ValidationError):
            validate_text_value(
                field_type="text",
                configuration=normalize_text_configuration("text", {}),
                value=12,
            )
        with self.assertRaises(ValidationError):
            validate_text_value(
                field_type="text",
                configuration=normalize_text_configuration("text", {}),
                value="   ",
                required=True,
            )

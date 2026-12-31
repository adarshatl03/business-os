import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField
from entities.system_fields import (
    reject_client_system_value,
    validate_system_field_definition,
)
from identity.models import User
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "system-field-family.v1.json"


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class SystemFieldFixtureTests(SimpleTestCase):
    def setUp(self) -> None:
        self.fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    def test_shared_fixture_definitions_and_client_writes(self) -> None:
        for definition in self.fixture["definitions"]:
            normalized = validate_system_field_definition(
                field_type=definition["type"],
                configuration=definition["configuration"],
                default_value=definition["defaultValue"],
                required=True,
                read_only=definition["readOnly"],
                unique=definition["unique"],
            )
            if definition["type"] == "auto_number":
                self.assertEqual(normalized, {"prefix": "PR-", "pad": 4})
        for definition in self.fixture["invalidDefinitions"]:
            with self.assertRaises(ValidationError):
                validate_system_field_definition(
                    field_type=definition["type"],
                    configuration=definition["configuration"],
                    default_value=definition["defaultValue"],
                    required=True,
                    read_only=definition["readOnly"],
                    unique=definition["unique"],
                )
        for case in self.fixture["values"]:
            if case["valid"]:
                reject_client_system_value(case["value"])
            else:
                with self.assertRaises(ValidationError):
                    reject_client_system_value(case["value"])


class SystemFieldModelTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("system-field-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="System Field Org",
            slug="system-field-org",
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

    def test_system_fields_persist_as_read_only(self) -> None:
        field = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="request-number",
            label="Request number",
            field_type=EntityField.FieldType.AUTO_NUMBER,
            read_only=True,
            unique=True,
            configuration={"prefix": "PR-", "pad": 4},
        )
        field.refresh_from_db()
        self.assertEqual(field.configuration, {"prefix": "PR-", "pad": 4})
        self.assertTrue(field.read_only)
        status = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="status",
            label="Status",
            field_type=EntityField.FieldType.WORKFLOW_STATUS,
            read_only=True,
        )
        status.refresh_from_db()
        self.assertEqual(status.configuration, {})

    def test_client_defaults_and_writable_system_fields_are_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="request-number",
                label="Request number",
                field_type=EntityField.FieldType.AUTO_NUMBER,
                unique=True,
            )
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="status",
                label="Status",
                field_type=EntityField.FieldType.WORKFLOW_STATUS,
                read_only=True,
                default_value="draft",
            )
        with self.assertRaises(ValidationError):
            reject_client_system_value("PR-0001")

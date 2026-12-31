import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import FIELD_TYPES, Entity, EntityField
from identity.models import User
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "field-definition.v1.json"


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class FieldDefinitionFixtureTests(SimpleTestCase):
    def test_shared_fixture_uses_the_field_metadata_contract(self) -> None:
        payload = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(
            set(payload),
            {
                "id",
                "entityId",
                "alias",
                "label",
                "description",
                "type",
                "required",
                "unique",
                "readOnly",
                "searchable",
                "indexed",
                "defaultValue",
                "validation",
                "configuration",
                "status",
            },
        )
        self.assertIn(payload["type"], FIELD_TYPES)
        self.assertIsInstance(payload["validation"], list)
        self.assertIsInstance(payload["configuration"], dict)


class FieldContractTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("field-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Field Org",
            slug="field-org",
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

    def test_valid_field_contract_persists(self) -> None:
        field = EntityField(
            organization=self.organization,
            entity=self.entity,
            alias="amount",
            label="Amount",
            description="Requested amount",
            field_type=EntityField.FieldType.CURRENCY,
            required=True,
            indexed=True,
            validation=[{"kind": "min", "value": "0.00"}],
            configuration={"currency": "INR", "scale": 2},
        )
        field.full_clean()
        field.save()
        field.refresh_from_db()
        self.assertEqual(field.field_type, "currency")
        self.assertTrue(field.required)
        self.assertEqual(field.configuration["currency"], "INR")
        self.assertEqual(field.configuration["scale"], 2)
        self.assertEqual(field.configuration["precision"], 18)

    def test_invalid_field_contract_is_rejected(self) -> None:
        missing_label = EntityField(
            organization=self.organization,
            entity=self.entity,
            alias="notes",
            field_type=EntityField.FieldType.TEXT,
        )
        with self.assertRaises(ValidationError):
            missing_label.full_clean()
        unique_multiline = EntityField(
            organization=self.organization,
            entity=self.entity,
            alias="body",
            label="Body",
            field_type=EntityField.FieldType.MULTILINE,
            unique=True,
        )
        with self.assertRaises(ValidationError):
            unique_multiline.full_clean()
        bad_validation = EntityField(
            organization=self.organization,
            entity=self.entity,
            alias="code",
            label="Code",
            validation={"kind": "min"},
        )
        with self.assertRaises(ValidationError):
            bad_validation.full_clean()

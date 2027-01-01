import json
from pathlib import Path

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from applications.models import Application
from entities.attachment_fields import validate_attachment_field_definition
from entities.models import Entity, EntityField
from identity.models import User
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "attachment-field-family.v1.json"


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class AttachmentFieldFixtureTests(SimpleTestCase):
    def test_shared_fixture_definitions(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        for case in fixture["definitions"]:
            normalized = validate_attachment_field_definition(
                configuration=case["configuration"],
                default_value=case["defaultValue"],
            )
            self.assertEqual(normalized, case["configuration"])
        for case in fixture["invalidDefinitions"]:
            with self.assertRaises(ValidationError):
                validate_attachment_field_definition(
                    configuration=case["configuration"],
                    default_value=case["defaultValue"],
                )


class AttachmentFieldModelTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("attachment-field-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Attachment Field Org",
            slug="attachment-field-org",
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

    def test_searchable_attachment_fields_are_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="documents",
                label="Documents",
                field_type=EntityField.FieldType.ATTACHMENT,
                searchable=True,
            )

    def test_oversize_attachment_limits_are_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="too-many",
                label="Too many",
                field_type=EntityField.FieldType.ATTACHMENT,
                configuration={"maxFiles": 21},
            )
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="too-big",
                label="Too big",
                field_type=EntityField.FieldType.ATTACHMENT,
                configuration={"maxFileBytes": 10_485_761},
            )

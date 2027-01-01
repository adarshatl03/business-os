from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField
from identity.models import User
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class FieldSchemaTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("field-schema-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Field Schema Org",
            slug="field-schema-org",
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

    def test_incompatible_defaults_are_rejected_across_implemented_types(self) -> None:
        cases = [
            ("text", "item-name", "Item name", 12, {}),
            ("integer", "quantity", "Quantity", "5", {}),
            ("currency", "amount", "Amount", 60000, {}),
            ("date", "required-date", "Required date", "15/01/2027", {}),
            ("boolean", "confirmed", "Confirmed", "true", {}),
            ("user", "requester", "Requester", "Owner", {}),
        ]
        for field_type, alias, label, default_value, configuration in cases:
            with self.assertRaises(ValidationError):
                EntityField.objects.create(
                    organization=self.organization,
                    entity=self.entity,
                    alias=alias,
                    label=label,
                    field_type=field_type,
                    configuration=configuration,
                    default_value=default_value,
                )

    def test_attachment_fields_normalize_limits_and_reject_defaults(self) -> None:
        field = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="documents",
            label="Documents",
            field_type=EntityField.FieldType.ATTACHMENT,
        )
        field.refresh_from_db()
        self.assertEqual(field.configuration["kind"], "file")
        self.assertEqual(
            field.configuration["allowedTypes"],
            ["application/pdf", "image/png", "image/jpeg"],
        )
        self.assertEqual(field.configuration["maxFiles"], 5)
        image = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="photos",
            label="Photos",
            field_type=EntityField.FieldType.ATTACHMENT,
            configuration={"kind": "image", "maxFiles": 3},
        )
        image.refresh_from_db()
        self.assertEqual(image.configuration["allowedTypes"], ["image/png", "image/jpeg"])
        self.assertEqual(image.configuration["maxFiles"], 3)
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="receipts",
                label="Receipts",
                field_type=EntityField.FieldType.ATTACHMENT,
                default_value=["file-1"],
            )
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="scans",
                label="Scans",
                field_type=EntityField.FieldType.ATTACHMENT,
                configuration={"allowedTypes": ["application/x-msdownload"]},
            )

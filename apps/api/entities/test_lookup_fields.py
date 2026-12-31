import json
from pathlib import Path
from uuid import uuid4

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from applications.models import Application
from entities.lookup_fields import (
    canonical_lookup_id,
    validate_lookup_field_definition,
    validate_record_lookup_value,
)
from entities.models import Entity, EntityField
from identity.models import User
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "lookup-field-family.v1.json"


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class LookupFieldFixtureTests(SimpleTestCase):
    def setUp(self) -> None:
        self.fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))

    def test_shared_fixture_value_shapes(self) -> None:
        for case in self.fixture["values"]:
            if case["valid"]:
                self.assertEqual(canonical_lookup_id(case["value"]), case["canonical"])
            else:
                with self.assertRaises(ValidationError):
                    canonical_lookup_id(case["value"])
        self.assertEqual(self.fixture["definitions"][0]["type"], "user")
        self.assertEqual(
            self.fixture["definitions"][1]["configuration"]["targetEntityId"],
            "33333333-3333-4333-8333-333333333333",
        )
        self.assertGreater(len(self.fixture["invalidDefinitions"]), 0)
        with self.assertRaises(ValidationError):
            validate_record_lookup_value(value="Request 12")


class LookupFieldModelTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("lookup-field-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Lookup Field Org",
            slug="lookup-field-org",
        )
        bind_tenant(self.organization)
        workspace = Workspace.objects.get(organization=self.organization, is_default=True)
        self.application = Application.objects.create(
            organization=self.organization,
            workspace=workspace,
            name="Requests",
            slug="requests",
        )
        self.entity = Entity.objects.create(
            organization=self.organization,
            application=self.application,
            name="Request",
            alias="request",
        )
        self.vendor = Entity.objects.create(
            organization=self.organization,
            application=self.application,
            name="Vendor",
            alias="vendor",
        )
        self.other_owner = _activate_user("lookup-field-other@example.com")
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Lookup Field Other",
            slug="lookup-field-other",
        )
        bind_tenant(self.other_org)
        other_workspace = Workspace.objects.get(organization=self.other_org, is_default=True)
        other_application = Application.objects.create(
            organization=self.other_org,
            workspace=other_workspace,
            name="Requests",
            slug="requests",
        )
        self.foreign_entity = Entity.objects.create(
            organization=self.other_org,
            application=other_application,
            name="Vendor",
            alias="vendor",
        )
        bind_tenant(self.organization)

    def test_user_and_record_lookup_definitions_persist(self) -> None:
        user_field = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="requester",
            label="Requester",
            field_type=EntityField.FieldType.USER,
            default_value=str(self.owner.id),
        )
        user_field.refresh_from_db()
        self.assertEqual(user_field.configuration, {})
        lookup_field = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="vendor",
            label="Vendor",
            field_type=EntityField.FieldType.LOOKUP,
            configuration={"targetEntityId": str(self.vendor.id)},
            default_value=str(uuid4()),
        )
        lookup_field.refresh_from_db()
        self.assertEqual(lookup_field.configuration, {"targetEntityId": str(self.vendor.id)})

    def test_invalid_lookup_targets_and_defaults_are_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="vendor",
                label="Vendor",
                field_type=EntityField.FieldType.LOOKUP,
            )
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="vendor",
                label="Vendor",
                field_type=EntityField.FieldType.LOOKUP,
                configuration={"targetEntityId": str(self.foreign_entity.id)},
            )
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="requester",
                label="Requester",
                field_type=EntityField.FieldType.USER,
                default_value=str(self.other_owner.id),
            )
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="vendor",
                label="Vendor",
                field_type=EntityField.FieldType.LOOKUP,
                configuration={"targetEntityId": str(self.vendor.id)},
                default_value="Vendor 1",
            )
        archived = Entity.objects.create(
            organization=self.organization,
            application=self.application,
            name="Archived vendor",
            alias="archived-vendor",
            status=Entity.Status.ARCHIVED,
        )
        with self.assertRaises(ValidationError):
            validate_lookup_field_definition(
                field=EntityField(
                    organization=self.organization,
                    entity=self.entity,
                    alias="vendor",
                    label="Vendor",
                    field_type=EntityField.FieldType.LOOKUP,
                ),
                field_type="lookup",
                configuration={"targetEntityId": str(archived.id)},
                default_value=None,
                required=False,
            )
        other_app = Application.objects.create(
            organization=self.organization,
            workspace=Workspace.objects.get(organization=self.organization, is_default=True),
            name="Vendors",
            slug="vendors",
        )
        foreign_app_entity = Entity.objects.create(
            organization=self.organization,
            application=other_app,
            name="Vendor",
            alias="vendor",
        )
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="other-vendor",
                label="Other vendor",
                field_type=EntityField.FieldType.LOOKUP,
                configuration={"targetEntityId": str(foreign_app_entity.id)},
            )
        with self.assertRaises(ValidationError):
            EntityField.objects.create(
                organization=self.organization,
                entity=self.entity,
                alias="cascade-vendor",
                label="Cascade vendor",
                field_type=EntityField.FieldType.LOOKUP,
                configuration={
                    "targetEntityId": str(self.vendor.id),
                    "deletePolicy": "cascade",
                },
            )

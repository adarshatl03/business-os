from uuid import uuid4

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField, EntityFieldOption, EntityVersion
from identity.models import User
from records.models import EntityRecord
from records.validation import validate_record_write
from tenancy.models import Membership, Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class RecordWriteValidationTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("record-validate-owner@example.com")
        self.member = _activate_user("record-validate-member@example.com")
        self.outsider = _activate_user("record-validate-outsider@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Record Validate Org",
            slug="record-validate-org",
        )
        bind_tenant(self.organization)
        Membership.objects.create(
            organization=self.organization,
            user=self.member,
            role=Membership.Role.MEMBER,
            status=Membership.Status.ACTIVE,
        )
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
        self.vendor_schema = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.vendor,
            sequence=1,
            schema={"alias": "vendor", "fields": []},
            checksum="sha256:vendor-validate-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.vendor_record = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.vendor,
            schema_version=self.vendor_schema,
            data={},
            created_by=self.owner,
            updated_by=self.owner,
        )
        self.title = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            required=True,
        )
        self.amount = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="amount",
            label="Amount",
            field_type=EntityField.FieldType.CURRENCY,
            required=True,
        )
        self.department = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="department",
            label="Department",
            field_type=EntityField.FieldType.DROPDOWN,
        )
        self.option = EntityFieldOption.objects.create(
            organization=self.organization,
            field=self.department,
            label="Operations",
            sort_order=0,
        )
        self.requester = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="requester",
            label="Requester",
            field_type=EntityField.FieldType.USER,
        )
        self.related_vendor = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="vendor",
            label="Vendor",
            field_type=EntityField.FieldType.LOOKUP,
            configuration={"targetEntityId": str(self.vendor.id)},
        )
        self.record_id = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="record-id",
            label="Record ID",
            field_type=EntityField.FieldType.RECORD_ID,
            read_only=True,
            unique=True,
        )
        self.archived = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="notes",
            label="Notes",
            field_type=EntityField.FieldType.TEXT,
        )
        self.archived.status = EntityField.Status.ARCHIVED
        self.archived.save()
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:request-validate-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.other_owner = _activate_user("record-validate-other@example.com")
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Other Validate Org",
            slug="other-validate-org",
        )
        bind_tenant(self.organization)

    def _valid_payload(self, **overrides):  # type: ignore[no-untyped-def]
        payload = {
            str(self.title.id): "  Paper  ",
            str(self.amount.id): "60000.0",
            str(self.department.id): str(self.option.id).upper(),
            str(self.requester.id): str(self.member.id),
            str(self.related_vendor.id): str(self.vendor_record.id),
        }
        payload.update(overrides)
        return payload

    def test_valid_payload_is_canonicalized_without_cross_type_coercion(self) -> None:
        canonical = validate_record_write(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            payload=self._valid_payload(),
        )
        self.assertEqual(canonical[str(self.title.id)], "Paper")
        self.assertEqual(canonical[str(self.amount.id)], "60000.00")
        self.assertEqual(canonical[str(self.department.id)], str(self.option.id))
        self.assertEqual(canonical[str(self.requester.id)], str(self.member.id))
        self.assertEqual(canonical[str(self.related_vendor.id)], str(self.vendor_record.id))
        self.assertNotIn(str(self.record_id.id), canonical)

    def test_unknown_disallowed_and_invalid_values_are_rejected(self) -> None:
        cases = [
            {"amount": "60000.00"},
            {str(uuid4()): "Paper"},
            {str(self.archived.id): "Hidden"},
            {str(self.record_id.id): str(uuid4())},
            self._valid_payload(**{str(self.amount.id): 60000}),
            self._valid_payload(**{str(self.amount.id): "60000.000"}),
            self._valid_payload(**{str(self.department.id): "Operations"}),
            self._valid_payload(**{str(self.department.id): str(uuid4())}),
            self._valid_payload(**{str(self.requester.id): str(self.outsider.id)}),
            self._valid_payload(**{str(self.related_vendor.id): str(uuid4())}),
            self._valid_payload(**{str(self.title.id): ""}),
        ]
        omitted = self._valid_payload()
        omitted.pop(str(self.title.id))
        cases.append(omitted)
        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(ValidationError):
                    validate_record_write(
                        organization=self.organization,
                        entity=self.entity,
                        schema_version=self.schema_version,
                        payload=payload,
                    )

        archived_option = EntityFieldOption.objects.create(
            organization=self.organization,
            field=self.department,
            label="Finance",
            sort_order=1,
        )
        archived_option.status = EntityFieldOption.Status.ARCHIVED
        archived_option.save()
        with self.assertRaises(ValidationError):
            validate_record_write(
                organization=self.organization,
                entity=self.entity,
                schema_version=self.schema_version,
                payload=self._valid_payload(**{str(self.department.id): str(archived_option.id)}),
            )

        self.vendor_record.deleted_at = timezone.now()
        self.vendor_record.save()
        with self.assertRaises(ValidationError):
            validate_record_write(
                organization=self.organization,
                entity=self.entity,
                schema_version=self.schema_version,
                payload=self._valid_payload(),
            )

        bind_tenant(self.other_org)
        other_workspace = Workspace.objects.get(organization=self.other_org, is_default=True)
        other_application = Application.objects.create(
            organization=self.other_org,
            workspace=other_workspace,
            name="Requests",
            slug="requests",
        )
        other_vendor = Entity.objects.create(
            organization=self.other_org,
            application=other_application,
            name="Vendor",
            alias="vendor",
        )
        other_schema = EntityVersion.objects.create(
            organization=self.other_org,
            entity=other_vendor,
            sequence=1,
            schema={"alias": "vendor", "fields": []},
            checksum="sha256:other-vendor-1",
            published_by=self.other_owner,
            published_at=timezone.now(),
        )
        foreign_record = EntityRecord.objects.create(
            organization=self.other_org,
            entity=other_vendor,
            schema_version=other_schema,
            data={},
        )
        bind_tenant(self.organization)
        self.vendor_record.deleted_at = None
        self.vendor_record.save()
        with self.assertRaises(ValidationError):
            validate_record_write(
                organization=self.organization,
                entity=self.entity,
                schema_version=self.schema_version,
                payload=self._valid_payload(
                    **{str(self.related_vendor.id): str(foreign_record.id)}
                ),
            )
        self.assertEqual(EntityRecord.objects.filter(entity=self.entity).count(), 0)

    def test_non_object_payload_and_snapshot_fields_are_enforced(self) -> None:
        with self.assertRaises(ValidationError):
            validate_record_write(
                organization=self.organization,
                entity=self.entity,
                schema_version=self.schema_version,
                payload=["not-an-object"],
            )

        snapshot = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=2,
            schema={
                "alias": "request",
                "fields": [
                    {
                        "id": str(self.title.id),
                        "fieldType": "text",
                        "required": True,
                        "readOnly": False,
                        "status": "active",
                        "configuration": self.title.configuration,
                    }
                ],
            },
            checksum="sha256:request-validate-2",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        canonical = validate_record_write(
            organization=self.organization,
            entity=self.entity,
            schema_version=snapshot,
            payload={str(self.title.id): "Paper"},
        )
        self.assertEqual(canonical, {str(self.title.id): "Paper"})
        with self.assertRaises(ValidationError):
            validate_record_write(
                organization=self.organization,
                entity=self.entity,
                schema_version=snapshot,
                payload=self._valid_payload(),
            )

        self.amount.status = EntityField.Status.DEPRECATED
        self.amount.save()
        canonical = validate_record_write(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            payload=self._valid_payload(),
        )
        self.assertEqual(canonical[str(self.amount.id)], "60000.00")

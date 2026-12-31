from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.db import IntegrityError, connection
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from records.models import EntityRecord, RecordLink
from tenancy.models import Membership, Workspace
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant


def _csrf_client() -> APIClient:
    client = APIClient(enforce_csrf_checks=True)
    response = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=response.json()["csrfToken"])
    return client


def _activate_user(email: str, password: str) -> User:
    user = User.objects.create_user(email, password)
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


def _login(client: APIClient, email: str, password: str) -> None:
    response = client.post(
        "/api/v1/auth/login",
        {"email": email, "password": password},
        format="json",
    )
    if response.status_code != 200:
        raise AssertionError(response.content)
    csrf = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])


def _token_from_outbox() -> str:
    body = mail.outbox[-1].body
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    return lines[2]


class RecordLinkApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("link-owner@example.com", self.password)
        self.employee = _activate_user("link-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Link Org",
            slug="link-org",
        )
        bind_tenant(self.organization)
        invitation = issue_invitation(
            actor=self.owner,
            organization=self.organization,
            email=self.employee.email,
            role=Membership.Role.MEMBER,
        )
        accept_invitation(
            actor=self.employee,
            invitation_id=invitation.id,
            raw_token=_token_from_outbox(),
        )
        bind_tenant(self.organization)
        workspace = Workspace.objects.get(organization=self.organization, is_default=True)
        application = Application.objects.create(
            organization=self.organization,
            workspace=workspace,
            name="Requests",
            slug="requests",
        )
        self.vendor_entity = Entity.objects.create(
            organization=self.organization,
            application=application,
            name="Vendor",
            alias="vendor",
        )
        self.request_entity = Entity.objects.create(
            organization=self.organization,
            application=application,
            name="Request",
            alias="request",
        )
        self.vendor_name = EntityField.objects.create(
            organization=self.organization,
            entity=self.vendor_entity,
            alias="name",
            label="Name",
            field_type=EntityField.FieldType.TEXT,
            required=True,
        )
        self.title = EntityField.objects.create(
            organization=self.organization,
            entity=self.request_entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            required=True,
        )
        self.vendor_lookup = EntityField.objects.create(
            organization=self.organization,
            entity=self.request_entity,
            alias="vendor",
            label="Vendor",
            field_type=EntityField.FieldType.LOOKUP,
            configuration={"targetEntityId": str(self.vendor_entity.id)},
        )
        for field in (self.vendor_name, self.title, self.vendor_lookup):
            seed_default_field_permissions(organization=self.organization, field=field)
        self.vendor_schema = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.vendor_entity,
            sequence=1,
            schema={"alias": "vendor", "fields": []},
            checksum="sha256:link-vendor-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.request_schema = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.request_entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:link-request-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.other_owner = _activate_user("link-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Link Other",
            slug="link-other",
        )
        bind_tenant(self.other_org)
        other_workspace = Workspace.objects.get(organization=self.other_org, is_default=True)
        other_app = Application.objects.create(
            organization=self.other_org,
            workspace=other_workspace,
            name="Requests",
            slug="requests",
        )
        other_vendor_entity = Entity.objects.create(
            organization=self.other_org,
            application=other_app,
            name="Vendor",
            alias="vendor",
        )
        other_schema = EntityVersion.objects.create(
            organization=self.other_org,
            entity=other_vendor_entity,
            sequence=1,
            schema={"alias": "vendor", "fields": []},
            checksum="sha256:link-other-1",
            published_by=self.other_owner,
            published_at=timezone.now(),
        )
        self.foreign_vendor = EntityRecord.objects.create(
            organization=self.other_org,
            entity=other_vendor_entity,
            schema_version=other_schema,
            data={},
            created_by=self.other_owner,
            updated_by=self.other_owner,
        )
        bind_tenant(self.organization)

    def _collection_url(self, entity_id) -> str:  # type: ignore[no-untyped-def]
        return f"/api/v1/organizations/{self.organization.id}/entities/{entity_id}/records"

    def _detail_url(self, record_id: str) -> str:
        return f"/api/v1/organizations/{self.organization.id}/records/{record_id}"

    def test_lookup_writes_persist_same_tenant_links_and_reject_invalid_targets(self) -> None:
        vendor = self.employee_client.post(
            self._collection_url(self.vendor_entity.id),
            {
                "schemaVersionId": str(self.vendor_schema.id),
                "data": {str(self.vendor_name.id): "Acme"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(vendor.status_code, 201, vendor.content)
        vendor_id = vendor.json()["record"]["id"]
        created = self.employee_client.post(
            self._collection_url(self.request_entity.id),
            {
                "schemaVersionId": str(self.request_schema.id),
                "data": {
                    str(self.title.id): "Paper",
                    str(self.vendor_lookup.id): vendor_id,
                },
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        bind_tenant(self.organization)
        link = RecordLink.objects.get(source_record_id=record_id)
        self.assertEqual(str(link.target_record_id), vendor_id)
        self.assertEqual(link.target_entity_id, self.vendor_entity.id)
        self.assertEqual(link.source_field_id, self.vendor_lookup.id)
        self.assertEqual(link.relationship_id, self.vendor_lookup.id)

        wrong_type = self.employee_client.post(
            self._collection_url(self.request_entity.id),
            {
                "schemaVersionId": str(self.request_schema.id),
                "data": {
                    str(self.title.id): "Ink",
                    str(self.vendor_lookup.id): record_id,
                },
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(wrong_type.status_code, 400, wrong_type.content)

        foreign = self.employee_client.post(
            self._collection_url(self.request_entity.id),
            {
                "schemaVersionId": str(self.request_schema.id),
                "data": {
                    str(self.title.id): "Ink",
                    str(self.vendor_lookup.id): str(self.foreign_vendor.id),
                },
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(foreign.status_code, 400, foreign.content)

        unset = self.employee_client.patch(
            self._detail_url(record_id),
            {
                "schemaVersionId": str(self.request_schema.id),
                "expectedRecordVersion": 1,
                "changes": {},
                "unsetFieldIds": [str(self.vendor_lookup.id)],
            },
            format="json",
        )
        self.assertEqual(unset.status_code, 200, unset.content)
        bind_tenant(self.organization)
        self.assertFalse(RecordLink.objects.filter(source_record_id=record_id).exists())

        with connection.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO records_recordlink (
                    id, organization_id, source_record_id, source_entity_id,
                    source_field_id, relationship_id, target_record_id,
                    target_entity_id, created_at, updated_at
                ) VALUES (
                    %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW()
                )
                """,
                [
                    str(uuid4()),
                    str(self.organization.id),
                    record_id,
                    str(self.request_entity.id),
                    str(self.vendor_lookup.id),
                    str(self.vendor_lookup.id),
                    vendor_id,
                    str(self.vendor_entity.id),
                ],
            )
        with self.assertRaises(IntegrityError):
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO records_recordlink (
                        id, organization_id, source_record_id, source_entity_id,
                        source_field_id, relationship_id, target_record_id,
                        target_entity_id, created_at, updated_at
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW()
                    )
                    """,
                    [
                        str(uuid4()),
                        str(self.organization.id),
                        record_id,
                        str(self.request_entity.id),
                        str(self.vendor_lookup.id),
                        str(uuid4()),
                        vendor_id,
                        str(self.vendor_entity.id),
                    ],
                )

    def test_composite_fk_rejects_cross_tenant_target(self) -> None:
        vendor = self.employee_client.post(
            self._collection_url(self.vendor_entity.id),
            {
                "schemaVersionId": str(self.vendor_schema.id),
                "data": {str(self.vendor_name.id): "Acme"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(vendor.status_code, 201, vendor.content)
        created = self.employee_client.post(
            self._collection_url(self.request_entity.id),
            {
                "schemaVersionId": str(self.request_schema.id),
                "data": {str(self.title.id): "Paper"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        bind_tenant(self.organization)
        with self.assertRaises(IntegrityError):
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO records_recordlink (
                        id, organization_id, source_record_id, source_entity_id,
                        source_field_id, relationship_id, target_record_id,
                        target_entity_id, created_at, updated_at
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW()
                    )
                    """,
                    [
                        str(uuid4()),
                        str(self.organization.id),
                        created.json()["record"]["id"],
                        str(self.request_entity.id),
                        str(self.vendor_lookup.id),
                        str(self.vendor_lookup.id),
                        str(self.foreign_vendor.id),
                        str(self.foreign_vendor.entity_id),
                    ],
                )

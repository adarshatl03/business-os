from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import FieldPermission, Role
from records.models import EntityRecord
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


class RecordFieldMaskApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("mask-owner@example.com", self.password)
        self.employee = _activate_user("mask-employee@example.com", self.password)
        self.auditor = _activate_user("mask-auditor@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Mask Org",
            slug="mask-org",
        )
        bind_tenant(self.organization)
        memberships = {}
        for user in (self.employee, self.auditor):
            invitation = issue_invitation(
                actor=self.owner,
                organization=self.organization,
                email=user.email,
                role=Membership.Role.MEMBER,
            )
            memberships[user.email] = accept_invitation(
                actor=user,
                invitation_id=invitation.id,
                raw_token=_token_from_outbox(),
            )
            bind_tenant(self.organization)
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        assigned = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{memberships[self.auditor.email].id}/roles",
            {"roleKey": "auditor"},
            format="json",
        )
        self.assertEqual(assigned.status_code, 200, assigned.content)
        revoked = self.owner_client.delete(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{memberships[self.auditor.email].id}/roles/employee",
            format="json",
        )
        self.assertEqual(revoked.status_code, 200, revoked.content)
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
        self.title = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            required=True,
        )
        self.notes = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="notes",
            label="Notes",
            field_type=EntityField.FieldType.TEXT,
            read_only=True,
        )
        self.salary = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="salary",
            label="Salary",
            field_type=EntityField.FieldType.TEXT,
        )
        self.secret = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="secret",
            label="Secret",
            field_type=EntityField.FieldType.TEXT,
        )
        for field in (self.title, self.notes, self.salary):
            seed_default_field_permissions(organization=self.organization, field=field)
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        FieldPermission.objects.filter(
            organization=self.organization,
            role=employee_role,
            field_id=self.salary.id,
        ).update(access=FieldPermission.Access.HIDDEN)
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:mask-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.auditor_client = _csrf_client()
        _login(self.auditor_client, self.auditor.email, self.password)

    def _collection_url(self) -> str:
        return f"/api/v1/organizations/{self.organization.id}/entities/{self.entity.id}/records"

    def _detail_url(self, record_id: str) -> str:
        return f"/api/v1/organizations/{self.organization.id}/records/{record_id}"

    def test_hidden_fields_are_omitted_and_writes_do_not_name_them(self) -> None:
        created = self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": {str(self.title.id): "Paper"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record_id)
        stored.data[str(self.salary.id)] = "90000"
        stored.data[str(self.secret.id)] = "classified"
        stored.save(update_fields=["data", "updated_at"])

        detail = self.employee_client.get(self._detail_url(record_id))
        self.assertEqual(detail.status_code, 200, detail.content)
        employee_data = detail.json()["record"]["data"]
        self.assertEqual(employee_data[str(self.title.id)], "Paper")
        self.assertNotIn(str(self.salary.id), employee_data)
        self.assertNotIn(str(self.secret.id), employee_data)

        auditor = self.auditor_client.get(self._detail_url(record_id))
        self.assertEqual(auditor.status_code, 200, auditor.content)
        auditor_data = auditor.json()["record"]["data"]
        self.assertEqual(auditor_data[str(self.salary.id)], "90000")
        self.assertNotIn(str(self.secret.id), auditor_data)

        hidden_write = self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": {str(self.title.id): "Ink", str(self.salary.id): "1"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(hidden_write.status_code, 400, hidden_write.content)
        self.assertNotIn(str(self.salary.id), hidden_write.content.decode())

        read_only = self.employee_client.patch(
            self._detail_url(record_id),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.notes.id): "nope"},
            },
            format="json",
        )
        self.assertEqual(read_only.status_code, 400, read_only.content)
        self.assertIn(str(self.notes.id), read_only.content.decode())

        patched = self.employee_client.patch(
            self._detail_url(record_id),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.title.id): "Ink"},
            },
            format="json",
        )
        self.assertEqual(patched.status_code, 200, patched.content)
        self.assertNotIn(str(self.salary.id), patched.json()["record"]["data"])
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record_id)
        self.assertEqual(stored.data[str(self.salary.id)], "90000")
        self.assertEqual(stored.data[str(self.title.id)], "Ink")

    def test_revoked_field_write_hides_later_reads(self) -> None:
        created = self.employee_client.post(
            self._collection_url(),
            {
                "schemaVersionId": str(self.schema_version.id),
                "data": {str(self.title.id): "Paper"},
            },
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        bind_tenant(self.organization)
        FieldPermission.objects.filter(
            organization=self.organization,
            field_id=self.title.id,
            role__key="employee",
        ).update(access=FieldPermission.Access.HIDDEN)
        detail = self.employee_client.get(self._detail_url(record_id))
        self.assertEqual(detail.status_code, 200, detail.content)
        self.assertNotIn(str(self.title.id), detail.json()["record"]["data"])
        blocked = self.employee_client.patch(
            self._detail_url(record_id),
            {
                "schemaVersionId": str(self.schema_version.id),
                "expectedRecordVersion": 1,
                "changes": {str(self.title.id): "Ink"},
            },
            format="json",
        )
        self.assertEqual(blocked.status_code, 400, blocked.content)
        self.assertNotIn(str(self.title.id), blocked.content.decode())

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


class RecordScopeApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("scope-owner@example.com", self.password)
        self.employee = _activate_user("scope-employee@example.com", self.password)
        self.manager = _activate_user("scope-manager@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Scope Org",
            slug="scope-org",
        )
        bind_tenant(self.organization)
        memberships = {}
        for user in (self.employee, self.manager):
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
        self.employee_membership = memberships[self.employee.email]
        self.manager_membership = memberships[self.manager.email]
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        assigned = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{self.manager_membership.id}/roles",
            {"roleKey": "manager"},
            format="json",
        )
        self.assertEqual(assigned.status_code, 200, assigned.content)
        revoked = self.owner_client.delete(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{self.manager_membership.id}/roles/employee",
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
        seed_default_field_permissions(organization=self.organization, field=self.title)
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:scope-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.manager_client = _csrf_client()
        _login(self.manager_client, self.manager.email, self.password)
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
        self.record_id = created.json()["record"]["id"]

    def _collection_url(self) -> str:
        return f"/api/v1/organizations/{self.organization.id}/entities/{self.entity.id}/records"

    def _detail_url(self, record_id: str) -> str:
        return f"/api/v1/organizations/{self.organization.id}/records/{record_id}"

    def test_manager_assigned_scope_hides_unassigned_records(self) -> None:
        listed = self.manager_client.get(self._collection_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(listed.json()["items"], [])
        detail = self.manager_client.get(self._detail_url(self.record_id))
        self.assertEqual(detail.status_code, 404)
        own = self.employee_client.get(self._collection_url())
        self.assertEqual(own.status_code, 200, own.content)
        self.assertEqual([item["id"] for item in own.json()["items"]], [self.record_id])

    def test_own_and_assigned_union_keeps_own_records_visible(self) -> None:
        assigned = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{self.employee_membership.id}/roles",
            {"roleKey": "manager"},
            format="json",
        )
        self.assertEqual(assigned.status_code, 200, assigned.content)
        listed = self.employee_client.get(self._collection_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual([item["id"] for item in listed.json()["items"]], [self.record_id])

    def test_revoked_employee_role_blocks_subsequent_record_reads(self) -> None:
        revoked = self.owner_client.delete(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{self.employee_membership.id}/roles/employee",
            format="json",
        )
        self.assertEqual(revoked.status_code, 200, revoked.content)
        listed = self.employee_client.get(self._collection_url())
        self.assertEqual(listed.status_code, 403)
        detail = self.employee_client.get(self._detail_url(self.record_id))
        self.assertEqual(detail.status_code, 403)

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
from policy.models import PermissionPolicy, Role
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


class RecordBulkDeleteApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("bulk-delete-owner@example.com", self.password)
        self.employee = _activate_user("bulk-delete-employee@example.com", self.password)
        self.peer = _activate_user("bulk-delete-peer@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Bulk Delete Org",
            slug="bulk-delete-org",
        )
        bind_tenant(self.organization)
        for user in (self.employee, self.peer):
            invitation = issue_invitation(
                actor=self.owner,
                organization=self.organization,
                email=user.email,
                role=Membership.Role.MEMBER,
            )
            accept_invitation(
                actor=user,
                invitation_id=invitation.id,
                raw_token=_token_from_outbox(),
            )
            bind_tenant(self.organization)
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        PermissionPolicy.objects.create(
            organization=self.organization,
            role=employee_role,
            scope_type=PermissionPolicy.ScopeType.ORGANIZATION,
            action="record.delete",
            effect=PermissionPolicy.Effect.ALLOW,
            predicate={"record_scope": "own"},
        )
        self.organization.policy_revision += 1
        self.organization.save(update_fields=["policy_revision", "updated_at"])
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
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        seed_default_field_permissions(organization=self.organization, field=self.title)
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:bulk-delete-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.own = self._record(self.employee, "Own paper")
        self.second = self._record(self.employee, "Own ink")
        self.peer_record = self._record(self.peer, "Peer paper")
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.other_owner = _activate_user("bulk-delete-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Bulk Delete Other",
            slug="bulk-delete-other",
        )
        bind_tenant(self.organization)

    def _record(self, actor: User, title: str) -> EntityRecord:
        return EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data={str(self.title.id): title},
            created_by=actor,
            updated_by=actor,
        )

    def _url(self, organization_id=None, entity_id=None) -> str:  # type: ignore[no-untyped-def]
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}/entities/"
            f"{entity_id or self.entity.id}/records/bulk-delete"
        )

    def test_bulk_delete_reports_per_record_results_and_enforces_the_cap(self) -> None:
        mixed = self.employee_client.post(
            self._url(),
            {
                "records": [
                    {"id": str(self.own.id), "recordVersion": 1},
                    {"id": str(self.peer_record.id), "recordVersion": 1},
                    {"id": str(self.second.id), "recordVersion": 99},
                ]
            },
            format="json",
        )
        self.assertEqual(mixed.status_code, 200, mixed.content)
        payload = mixed.json()
        self.assertEqual(payload["requested"], 3)
        self.assertEqual(payload["succeeded"], 1)
        self.assertEqual(payload["failed"], 2)
        by_id = {item["id"]: item for item in payload["results"]}
        self.assertEqual(by_id[str(self.own.id)]["status"], "deleted")
        self.assertEqual(by_id[str(self.peer_record.id)]["code"], "NOT_FOUND")
        self.assertEqual(by_id[str(self.second.id)]["code"], "RECORD_VERSION_CONFLICT")
        self.assertNotIn("Peer paper", mixed.content.decode())
        bind_tenant(self.organization)
        self.own.refresh_from_db()
        self.peer_record.refresh_from_db()
        self.second.refresh_from_db()
        self.assertIsNotNone(self.own.deleted_at)
        self.assertIsNone(self.peer_record.deleted_at)
        self.assertIsNone(self.second.deleted_at)

        too_many = self.employee_client.post(
            self._url(),
            {"records": [{"id": str(uuid4()), "recordVersion": 1} for _ in range(51)]},
            format="json",
        )
        self.assertEqual(too_many.status_code, 400, too_many.content)

        foreign = self.employee_client.post(
            self._url(organization_id=self.other_org.id),
            {"records": [{"id": str(self.second.id), "recordVersion": 1}]},
            format="json",
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)

    def test_bulk_delete_requires_grant_and_csrf(self) -> None:
        anonymous = APIClient(enforce_csrf_checks=True)
        denied = anonymous.post(
            self._url(),
            {"records": [{"id": str(self.second.id), "recordVersion": 1}]},
            format="json",
        )
        self.assertEqual(denied.status_code, 401, denied.content)
        missing_csrf = _csrf_client()
        _login(missing_csrf, self.employee.email, self.password)
        missing_csrf.credentials()
        csrf_denied = missing_csrf.post(
            self._url(),
            {"records": [{"id": str(self.second.id), "recordVersion": 1}]},
            format="json",
        )
        self.assertEqual(csrf_denied.status_code, 403, csrf_denied.content)
        bind_tenant(self.organization)
        PermissionPolicy.objects.filter(
            organization=self.organization,
            action="record.delete",
        ).delete()
        self.organization.policy_revision += 1
        self.organization.save(update_fields=["policy_revision", "updated_at"])
        forbidden = self.employee_client.post(
            self._url(),
            {"records": [{"id": str(self.second.id), "recordVersion": 1}]},
            format="json",
        )
        self.assertEqual(forbidden.status_code, 403, forbidden.content)
        bind_tenant(self.organization)
        self.second.refresh_from_db()
        self.assertIsNone(self.second.deleted_at)

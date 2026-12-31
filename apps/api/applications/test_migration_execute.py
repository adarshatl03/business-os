from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application, ApplicationVersion
from entities.models import Entity
from identity.models import User
from records.models import RecordUniqueValue
from tenancy.models import Membership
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


class MigrationExecuteApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("execute-owner@example.com", self.password)
        self.builder = _activate_user("execute-builder@example.com", self.password)
        self.employee = _activate_user("execute-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Execute Org",
            slug="execute-org",
        )
        bind_tenant(self.organization)
        for user in (self.builder, self.employee):
            invitation = issue_invitation(
                actor=self.owner,
                organization=self.organization,
                email=user.email,
                role=Membership.Role.MEMBER,
            )
            membership = accept_invitation(
                actor=user,
                invitation_id=invitation.id,
                raw_token=_token_from_outbox(),
            )
            if user == self.builder:
                self.builder_membership = membership
            bind_tenant(self.organization)
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        assigned = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{self.builder_membership.id}/roles",
            {"roleKey": "builder"},
            format="json",
        )
        self.assertEqual(assigned.status_code, 200, assigned.content)
        self.builder_client = _csrf_client()
        _login(self.builder_client, self.builder.email, self.password)
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        created = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications",
            {"name": "Requests"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.application_id = created.json()["application"]["id"]
        self.draft_revision = created.json()["application"]["draftRevision"]
        attached = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities"
            ),
            {"expectedDraftRevision": self.draft_revision, "name": "Purchase request"},
            format="json",
        )
        self.assertEqual(attached.status_code, 201, attached.content)
        self.entity_id = attached.json()["entity"]["id"]
        self.draft_revision = attached.json()["draftRevision"]

    def _fields_url(self, suffix: str = "") -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/entities/{self.entity_id}/fields{suffix}"
        )

    def _add_field(self, payload: dict) -> dict:
        created = self.builder_client.post(
            self._fields_url(),
            {"expectedDraftRevision": self.draft_revision, **payload},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        self.draft_revision = created.json()["draftRevision"]
        return created.json()["field"]

    def _publish(self) -> str:
        published = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/publish"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(published.status_code, 200, published.content)
        bind_tenant(self.organization)
        return str(Entity.objects.get(pk=self.entity_id).active_version_id)

    def _create_record(self, schema_id: str, data: dict) -> str:
        created = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity_id}/records",
            {"schemaVersionId": schema_id, "data": data},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        return created.json()["record"]["id"]

    def _preview_and_approve(self) -> str:
        preview = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/migrations/preview"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(preview.status_code, 200, preview.content)
        preview_id = preview.json()["previewId"]
        approved = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/migrations/{preview_id}/approve"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.content)
        return preview_id

    def test_execute_publishes_only_after_clean_approved_dry_run(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        schema_id = self._publish()
        record_id = self._create_record(schema_id, {title["id"]: "Paper"})
        unique = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision, "unique": True},
            format="json",
        )
        self.assertEqual(unique.status_code, 200, unique.content)
        self.draft_revision = unique.json()["draftRevision"]
        blocked_publish = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/publish"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(blocked_publish.status_code, 409, blocked_publish.content)
        self.assertEqual(blocked_publish.json()["error"]["code"], "MIGRATION_REQUIRED")
        preview_id = self._preview_and_approve()
        executed = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/migrations/{preview_id}/execute"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(executed.status_code, 200, executed.content)
        bind_tenant(self.organization)
        application = Application.objects.get(pk=self.application_id)
        self.assertEqual(str(application.active_version_id), executed.json()["version"]["id"])
        self.assertEqual(ApplicationVersion.objects.filter(application=application).count(), 2)
        self.assertTrue(
            RecordUniqueValue.objects.filter(
                organization=self.organization,
                record_id=record_id,
                field_id=title["id"],
            ).exists()
        )

    def test_invalid_rows_leave_the_published_version_unchanged(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        schema_id = self._publish()
        self._create_record(schema_id, {title["id"]: "Paper"})
        notes = self._add_field({"label": "Notes", "fieldType": "text", "required": True})
        bind_tenant(self.organization)
        version_id = Application.objects.get(pk=self.application_id).active_version_id
        preview_id = self._preview_and_approve()
        refused = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/migrations/{preview_id}/execute"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(refused.status_code, 400, refused.content)
        bind_tenant(self.organization)
        application = Application.objects.get(pk=self.application_id)
        self.assertEqual(application.active_version_id, version_id)
        self.assertEqual(ApplicationVersion.objects.filter(application=application).count(), 1)
        self.assertTrue(notes["required"])
        employee = self.employee_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/migrations/{preview_id}/execute"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(employee.status_code, 403, employee.content)

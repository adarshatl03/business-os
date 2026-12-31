import json
from pathlib import Path
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application, ApplicationVersion
from audit.models import AuditEvent
from entities.models import Entity
from identity.models import User
from records.models import EntityRecord
from tenancy.models import Membership
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "application-rollback.v1.json"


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


class ApplicationRollbackFixtureTests(SimpleTestCase):
    def test_shared_fixture_forbids_rewriting_records_or_snapshots(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fixture["formatVersion"], 1)
        self.assertFalse(fixture["rewritesRecordData"])
        self.assertFalse(fixture["rewritesPublishedSnapshots"])
        self.assertTrue(fixture["requiresCompatibleRecords"])


class ApplicationRollbackApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("rollback-api-owner@example.com", self.password)
        self.builder = _activate_user("rollback-api-builder@example.com", self.password)
        self.employee = _activate_user("rollback-api-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Rollback API Org",
            slug="rollback-api-org",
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
        self.other_owner = _activate_user("rollback-api-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Rollback API Other",
            slug="rollback-api-other",
        )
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

    def _url(self, action: str, application_id: str | None = None, organization_id=None) -> str:
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}/applications/"
            f"{application_id or self.application_id}/{action}"
        )

    def _publish_title(self, *, required: bool = True) -> tuple[str, str, str, str]:
        entity = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities"
            ),
            {"expectedDraftRevision": self.draft_revision, "name": "Purchase request"},
            format="json",
        )
        self.assertEqual(entity.status_code, 201, entity.content)
        self.draft_revision = entity.json()["draftRevision"]
        entity_id = entity.json()["entity"]["id"]
        field = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities/{entity_id}/fields"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Title",
                "fieldType": "text",
                "required": required,
            },
            format="json",
        )
        self.assertEqual(field.status_code, 201, field.content)
        self.draft_revision = field.json()["draftRevision"]
        published = self.builder_client.post(
            self._url("publish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(published.status_code, 200, published.content)
        bind_tenant(self.organization)
        entity_row = Entity.objects.get(pk=entity_id)
        return (
            entity_id,
            field.json()["field"]["id"],
            str(entity_row.active_version_id),
            published.json()["version"]["id"],
        )

    def test_compatible_rollback_republishes_snapshot_without_rewriting_records(self) -> None:
        entity_id, field_id, first_schema_id, first_version_id = self._publish_title()
        created = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{entity_id}/records",
            {"schemaVersionId": first_schema_id, "data": {field_id: "Paper"}},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        renamed = self.builder_client.patch(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities/{entity_id}/fields/{field_id}"
            ),
            {"expectedDraftRevision": self.draft_revision, "label": "Request title"},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.draft_revision = renamed.json()["draftRevision"]
        second = self.builder_client.post(
            self._url("publish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(second.status_code, 200, second.content)
        bind_tenant(self.organization)
        first = ApplicationVersion.objects.get(pk=first_version_id)
        first_checksum = first.checksum
        rolled = self.builder_client.post(
            self._url("rollback"),
            {"expectedDraftRevision": self.draft_revision, "versionId": first_version_id},
            format="json",
        )
        self.assertEqual(rolled.status_code, 200, rolled.content)
        self.assertEqual(rolled.json()["application"]["status"], "published")
        self.assertEqual(rolled.json()["application"]["activeVersionId"], first_version_id)
        self.assertEqual(rolled.json()["version"]["id"], first_version_id)
        bind_tenant(self.organization)
        application = Application.objects.get(pk=self.application_id)
        self.assertEqual(str(application.active_version_id), first_version_id)
        entity = Entity.objects.get(pk=entity_id)
        self.assertEqual(str(entity.active_version_id), first_schema_id)
        stored = EntityRecord.objects.get(pk=created.json()["record"]["id"])
        self.assertEqual(stored.data[field_id], "Paper")
        self.assertEqual(stored.record_version, 1)
        self.assertEqual(str(stored.schema_version_id), first_schema_id)
        first.refresh_from_db()
        self.assertEqual(first.checksum, first_checksum)
        self.assertEqual(ApplicationVersion.objects.filter(application=application).count(), 2)
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="application.rollback",
            ).exists()
        )

    def test_incompatible_rollback_is_rejected_without_changing_live_pointer(self) -> None:
        entity_id, field_id, first_schema_id, first_version_id = self._publish_title(required=True)
        created = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{entity_id}/records",
            {"schemaVersionId": first_schema_id, "data": {field_id: "Paper"}},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        relaxed = self.builder_client.patch(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities/{entity_id}/fields/{field_id}"
            ),
            {"expectedDraftRevision": self.draft_revision, "required": False},
            format="json",
        )
        self.assertEqual(relaxed.status_code, 200, relaxed.content)
        self.draft_revision = relaxed.json()["draftRevision"]
        notes = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities/{entity_id}/fields"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Notes",
                "fieldType": "text",
            },
            format="json",
        )
        self.assertEqual(notes.status_code, 201, notes.content)
        self.draft_revision = notes.json()["draftRevision"]
        notes_id = notes.json()["field"]["id"]
        second = self.builder_client.post(
            self._url("publish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(second.status_code, 200, second.content)
        bind_tenant(self.organization)
        second_schema_id = str(Entity.objects.get(pk=entity_id).active_version_id)
        blank = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{entity_id}/records",
            {"schemaVersionId": second_schema_id, "data": {notes_id: "Later note"}},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(blank.status_code, 201, blank.content)
        current_version_id = second.json()["version"]["id"]
        blocked = self.builder_client.post(
            self._url("rollback"),
            {"expectedDraftRevision": self.draft_revision, "versionId": first_version_id},
            format="json",
        )
        self.assertEqual(blocked.status_code, 400, blocked.content)
        self.assertEqual(
            blocked.json()["error"]["fields"][0]["message"],
            "Rollback is incompatible with current records.",
        )
        bind_tenant(self.organization)
        application = Application.objects.get(pk=self.application_id)
        self.assertEqual(str(application.active_version_id), current_version_id)
        self.assertEqual(
            str(Entity.objects.get(pk=entity_id).active_version_id),
            second_schema_id,
        )
        stored_blank = EntityRecord.objects.get(pk=blank.json()["record"]["id"])
        self.assertNotIn(field_id, stored_blank.data)
        self.assertEqual(stored_blank.data[notes_id], "Later note")

    def test_rollback_requires_publish_grant_and_hides_foreign_apps(self) -> None:
        _entity_id, _field_id, _schema_id, version_id = self._publish_title()
        payload = {"expectedDraftRevision": self.draft_revision, "versionId": version_id}
        employee = self.employee_client.post(self._url("rollback"), payload, format="json")
        self.assertEqual(employee.status_code, 403, employee.content)
        owner = self.owner_client.post(self._url("rollback"), payload, format="json")
        self.assertEqual(owner.status_code, 403, owner.content)
        missing = self.builder_client.post(
            self._url("rollback", application_id=str(uuid4())),
            payload,
            format="json",
        )
        self.assertEqual(missing.status_code, 404, missing.content)
        foreign = self.builder_client.post(
            self._url("rollback", organization_id=self.other_org.id),
            payload,
            format="json",
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        stale = self.builder_client.post(
            self._url("rollback"),
            {"expectedDraftRevision": 1, "versionId": version_id},
            format="json",
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        anonymous = APIClient().post(self._url("rollback"), payload, format="json")
        self.assertEqual(anonymous.status_code, 401, anonymous.content)

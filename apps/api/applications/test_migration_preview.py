import json
from pathlib import Path
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application, SchemaMigrationPreview
from entities.models import Entity
from identity.models import User
from records.models import EntityRecord
from tenancy.models import Membership
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "migration-preview.v1.json"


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


class MigrationPreviewFixtureTests(SimpleTestCase):
    def test_shared_fixture_lists_dry_run_contract(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fixture["formatVersion"], 1)
        self.assertIn("REQUIRED", fixture["issueCodes"])
        self.assertTrue(fixture["omitsRecordIds"])


class MigrationPreviewApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("preview-owner@example.com", self.password)
        self.builder = _activate_user("preview-builder@example.com", self.password)
        self.employee = _activate_user("preview-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Preview Org",
            slug="preview-org",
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
        self.other_owner = _activate_user("preview-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Preview Other",
            slug="preview-other",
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

    def _preview_url(self) -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/migrations/preview"
        )

    def _approve_url(self, preview_id: str) -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/migrations/{preview_id}/approve"
        )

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

    def test_dry_run_reports_invalid_rows_and_backfill_without_record_ids(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        schema_id = self._publish()
        first = self._create_record(schema_id, {title["id"]: "Paper"})
        second = self._create_record(schema_id, {title["id"]: "Paper"})
        notes = self._add_field({"label": "Notes", "fieldType": "text", "required": True})
        unique = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision, "unique": True},
            format="json",
        )
        self.assertEqual(unique.status_code, 200, unique.content)
        self.draft_revision = unique.json()["draftRevision"]
        preview = self.builder_client.post(
            self._preview_url(),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(preview.status_code, 200, preview.content)
        payload = preview.json()
        self.assertEqual(payload["classification"], "migration_required")
        self.assertFalse(payload["approved"])
        self.assertEqual(payload["scannedRecordCount"], 2)
        self.assertGreaterEqual(payload["invalidRowCount"], 1)
        self.assertGreaterEqual(payload["impactedRecordCount"], 1)
        self.assertIn("REQUIRED", [item["code"] for item in payload["issues"]])
        self.assertIn("UNIQUE_CONFLICT", [item["code"] for item in payload["issues"]])
        self.assertIn("backfill", [item["action"] for item in payload["suggestedBackfill"]])
        self.assertIn("deduplicate", [item["action"] for item in payload["suggestedBackfill"]])
        body = preview.content.decode()
        self.assertNotIn(first, body)
        self.assertNotIn(second, body)
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=second)
        self.assertNotIn(notes["id"], stored.data)
        self.assertEqual(stored.data.get(title["id"]), "Paper")
        application = Application.objects.get(pk=self.application_id)
        published_version = application.active_version_id
        approved = self.builder_client.post(
            self._approve_url(payload["previewId"]),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.content)
        self.assertTrue(approved.json()["approved"])
        replay = self.builder_client.post(
            self._approve_url(payload["previewId"]),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(replay.status_code, 200, replay.content)
        self.assertTrue(replay.json()["approved"])
        bind_tenant(self.organization)
        application.refresh_from_db()
        self.assertEqual(application.active_version_id, published_version)
        approved_count = SchemaMigrationPreview.objects.filter(approved_at__isnull=False).count()
        self.assertEqual(approved_count, 1)

    def test_approval_rejects_stale_draft_and_hides_foreign_previews(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text"})
        self._publish()
        preview = self.builder_client.post(
            self._preview_url(),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(preview.status_code, 200, preview.content)
        preview_id = preview.json()["previewId"]
        renamed = self.builder_client.patch(
            self._fields_url(f"/{title['id']}"),
            {"expectedDraftRevision": self.draft_revision, "label": "Request title"},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        stale = self.builder_client.post(
            self._approve_url(preview_id),
            {"expectedDraftRevision": renamed.json()["draftRevision"]},
            format="json",
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        employee = self.employee_client.post(
            self._preview_url(),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(employee.status_code, 403, employee.content)
        owner = self.owner_client.post(
            self._preview_url(),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(owner.status_code, 403, owner.content)
        foreign = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.other_org.id}/applications/"
                f"{self.application_id}/migrations/preview"
            ),
            {"expectedDraftRevision": 1},
            format="json",
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        anonymous = APIClient().post(
            self._preview_url(),
            {"expectedDraftRevision": 1},
            format="json",
        )
        self.assertEqual(anonymous.status_code, 401, anonymous.content)

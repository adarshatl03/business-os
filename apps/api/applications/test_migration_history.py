import json
from pathlib import Path
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from entities.models import Entity
from identity.models import User
from records.models import EntityRecord
from tenancy.models import Membership
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "migration-history.v1.json"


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


class MigrationHistoryFixtureTests(SimpleTestCase):
    def test_shared_fixture_lists_history_contract(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fixture["formatVersion"], 1)
        self.assertIn("failed", fixture["statuses"])
        self.assertEqual(fixture["progressComplete"], 100)
        self.assertTrue(fixture["omitsRecordIds"])
        self.assertEqual(fixture["requiredGrant"], "application.configure")


class MigrationHistoryApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("history-owner@example.com", self.password)
        self.builder = _activate_user("history-builder@example.com", self.password)
        self.employee = _activate_user("history-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="History Org",
            slug="history-org",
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
        self.other_owner = _activate_user("history-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="History Other",
            slug="history-other",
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

    def _url(self, suffix: str) -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}{suffix}"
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

    def _publish(self) -> tuple[str, str]:
        published = self.builder_client.post(
            self._url("/publish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(published.status_code, 200, published.content)
        bind_tenant(self.organization)
        return (
            str(Entity.objects.get(pk=self.entity_id).active_version_id),
            published.json()["version"]["id"],
        )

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
            self._url("/migrations/preview"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(preview.status_code, 200, preview.content)
        preview_id = preview.json()["previewId"]
        approved = self.builder_client.post(
            self._url(f"/migrations/{preview_id}/approve"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.content)
        return preview_id

    def test_failed_and_successful_runs_record_actor_progress_and_reconciliation(self) -> None:
        title = self._add_field({"label": "Title", "fieldType": "text", "required": True})
        schema_id, version_id = self._publish()
        record_id = self._create_record(schema_id, {title["id"]: "Paper"})
        notes = self._add_field({"label": "Notes", "fieldType": "text", "required": True})
        preview_id = self._preview_and_approve()
        refused = self.builder_client.post(
            self._url(f"/migrations/{preview_id}/execute"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(refused.status_code, 400, refused.content)
        history = self.builder_client.get(self._url("/migrations/history"))
        self.assertEqual(history.status_code, 200, history.content)
        runs = history.json()["runs"]
        self.assertEqual(len(runs), 1)
        failed = runs[0]
        self.assertEqual(failed["status"], "failed")
        self.assertEqual(failed["progress"], 0)
        self.assertEqual(failed["previewId"], preview_id)
        self.assertEqual(failed["executedById"], str(self.builder.id))
        self.assertEqual(failed["previewedById"], str(self.builder.id))
        self.assertEqual(failed["approvedById"], str(self.builder.id))
        self.assertEqual(failed["sourceVersionId"], version_id)
        self.assertIsNone(failed["publishedVersionId"])
        self.assertEqual(failed["failureCode"], "VALIDATION_FAILED")
        self.assertEqual(failed["reconciliation"]["activeVersionId"], version_id)
        self.assertTrue(failed["reconciliation"]["recoverable"])
        self.assertNotIn(record_id, history.content.decode())
        detail = self.builder_client.get(self._url(f"/migrations/history/{failed['id']}"))
        self.assertEqual(detail.status_code, 200, detail.content)
        self.assertEqual(detail.json()["id"], failed["id"])
        self.assertEqual(detail.json()["failureMessage"], failed["failureMessage"])
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record_id)
        stored.data = {**stored.data, notes["id"]: "Filled"}
        stored.save(update_fields=["data", "updated_at"])
        retry_preview = self._preview_and_approve()
        executed = self.builder_client.post(
            self._url(f"/migrations/{retry_preview}/execute"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(executed.status_code, 200, executed.content)
        recovered = self.builder_client.get(self._url("/migrations/history"))
        self.assertEqual(recovered.status_code, 200, recovered.content)
        recovered_runs = recovered.json()["runs"]
        self.assertEqual(len(recovered_runs), 2)
        succeeded = recovered_runs[0]
        self.assertEqual(succeeded["status"], "succeeded")
        self.assertEqual(succeeded["progress"], 100)
        self.assertEqual(succeeded["publishedVersionId"], executed.json()["version"]["id"])
        self.assertIsNone(succeeded["failureCode"])
        self.assertEqual(
            succeeded["reconciliation"]["activeVersionId"],
            executed.json()["version"]["id"],
        )
        self.assertTrue(succeeded["reconciliation"]["recoverable"])
        self.assertNotIn(record_id, recovered.content.decode())
        self.assertEqual(recovered_runs[1]["status"], "failed")

    def test_history_requires_configure_grant_and_hides_foreign_apps(self) -> None:
        self._add_field({"label": "Title", "fieldType": "text", "required": True})
        self._publish()
        owner = self.owner_client.get(self._url("/migrations/history"))
        self.assertEqual(owner.status_code, 403, owner.content)
        employee = self.employee_client.get(self._url("/migrations/history"))
        self.assertEqual(employee.status_code, 403, employee.content)
        missing = self.builder_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{uuid4()}/migrations/history"
        )
        self.assertEqual(missing.status_code, 404, missing.content)
        missing_run = self.builder_client.get(self._url(f"/migrations/history/{uuid4()}"))
        self.assertEqual(missing_run.status_code, 404, missing_run.content)
        foreign = self.builder_client.get(
            f"/api/v1/organizations/{self.other_org.id}/applications/"
            f"{self.application_id}/migrations/history"
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        anonymous = APIClient().get(self._url("/migrations/history"))
        self.assertEqual(anonymous.status_code, 401, anonymous.content)

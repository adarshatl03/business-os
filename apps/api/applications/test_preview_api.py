import json
from pathlib import Path
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.preview import PREVIEW_MODES
from identity.models import User
from records.models import EntityRecord
from tenancy.models import Membership
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant

FIXTURE_PATH = Path(__file__).resolve().parents[3] / "contracts" / "application-preview.v1.json"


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


class ApplicationPreviewFixtureTests(SimpleTestCase):
    def test_shared_fixture_defines_isolated_preview_modes(self) -> None:
        fixture = json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
        self.assertEqual(fixture["formatVersion"], 1)
        self.assertEqual(tuple(fixture["modes"]), PREVIEW_MODES)
        self.assertEqual(fixture["defaultMode"], "synthetic")
        self.assertFalse(fixture["mutatesLiveRecords"])


class ApplicationPreviewApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("preview-api-owner@example.com", self.password)
        self.builder = _activate_user("preview-api-builder@example.com", self.password)
        self.employee = _activate_user("preview-api-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Preview API Org",
            slug="preview-api-org",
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
        self.other_owner = _activate_user("preview-api-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Preview API Other",
            slug="preview-api-other",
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
        revoked = self.owner_client.delete(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{self.builder_membership.id}/roles/employee",
            format="json",
        )
        self.assertEqual(revoked.status_code, 200, revoked.content)
        bind_tenant(self.organization)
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

    def _preview_url(
        self,
        *,
        application_id: str | None = None,
        organization_id=None,
        mode: str | None = None,
    ) -> str:
        url = (
            f"/api/v1/organizations/{organization_id or self.organization.id}/applications/"
            f"{application_id or self.application_id}/preview"
        )
        if mode is not None:
            return f"{url}?mode={mode}"
        return url

    def _attach_published_title(self) -> tuple[str, str]:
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
            },
            format="json",
        )
        self.assertEqual(field.status_code, 201, field.content)
        self.draft_revision = field.json()["draftRevision"]
        published = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/publish"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(published.status_code, 200, published.content)
        detail = self.builder_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/entities/{entity_id}"
        )
        self.assertEqual(detail.status_code, 200, detail.content)
        return entity_id, field.json()["field"]["id"], detail.json()["entity"]["activeVersionId"]

    def test_synthetic_preview_uses_samples_and_never_loads_live_records(self) -> None:
        entity_id, field_id, schema_version_id = self._attach_published_title()
        created = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{entity_id}/records",
            {"schemaVersionId": schema_version_id, "data": {field_id: "Live customer title"}},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        bind_tenant(self.organization)
        before = EntityRecord.objects.filter(organization=self.organization).count()
        preview = self.builder_client.get(self._preview_url())
        self.assertEqual(preview.status_code, 200, preview.content)
        payload = preview.json()
        self.assertEqual(payload["mode"], "synthetic")
        self.assertFalse(payload["mutatesLiveRecords"])
        self.assertEqual(payload["entities"][0]["records"], [])
        self.assertEqual(payload["entities"][0]["fields"][0]["sampleValue"], "Sample text")
        self.assertNotIn("Live customer title", preview.content.decode())
        posted = self.builder_client.post(self._preview_url(), {}, format="json")
        self.assertEqual(posted.status_code, 405, posted.content)
        bind_tenant(self.organization)
        self.assertEqual(
            EntityRecord.objects.filter(organization=self.organization).count(),
            before,
        )
        stored = EntityRecord.objects.get(pk=created.json()["record"]["id"])
        self.assertEqual(stored.data[field_id], "Live customer title")
        self.assertEqual(stored.record_version, 1)

    def test_live_preview_is_explicit_read_only_and_denied_without_record_access(self) -> None:
        entity_id, field_id, schema_version_id = self._attach_published_title()
        created = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{entity_id}/records",
            {"schemaVersionId": schema_version_id, "data": {field_id: "Live customer title"}},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        denied = self.builder_client.get(self._preview_url(mode="live"))
        self.assertEqual(denied.status_code, 403, denied.content)
        assigned = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{self.builder_membership.id}/roles",
            {"roleKey": "employee"},
            format="json",
        )
        self.assertEqual(assigned.status_code, 200, assigned.content)
        bind_tenant(self.organization)
        own = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{entity_id}/records",
            {"schemaVersionId": schema_version_id, "data": {field_id: "Builder own title"}},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(own.status_code, 201, own.content)
        live = self.builder_client.get(self._preview_url(mode="live"))
        self.assertEqual(live.status_code, 200, live.content)
        payload = live.json()
        self.assertEqual(payload["mode"], "live")
        self.assertFalse(payload["mutatesLiveRecords"])
        titles = [record["data"].get(field_id) for record in payload["entities"][0]["records"]]
        self.assertEqual(titles, ["Builder own title"])
        self.assertNotIn("sampleValue", payload["entities"][0]["fields"][0])
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=own.json()["record"]["id"])
        self.assertEqual(stored.data[field_id], "Builder own title")
        self.assertEqual(stored.record_version, 1)

    def test_preview_requires_configure_and_hides_foreign_apps(self) -> None:
        invalid = self.builder_client.get(self._preview_url(mode="write"))
        self.assertEqual(invalid.status_code, 400, invalid.content)
        employee = self.employee_client.get(self._preview_url())
        self.assertEqual(employee.status_code, 403, employee.content)
        owner = self.owner_client.get(self._preview_url())
        self.assertEqual(owner.status_code, 403, owner.content)
        missing = self.builder_client.get(self._preview_url(application_id=str(uuid4())))
        self.assertEqual(missing.status_code, 404, missing.content)
        foreign = self.builder_client.get(self._preview_url(organization_id=self.other_org.id))
        self.assertEqual(foreign.status_code, 404, foreign.content)
        anonymous = APIClient().get(self._preview_url())
        self.assertEqual(anonymous.status_code, 401, anonymous.content)

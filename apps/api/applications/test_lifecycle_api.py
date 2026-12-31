from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application, ApplicationVersion
from audit.models import AuditEvent
from entities.models import Entity
from identity.models import User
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


class ApplicationLifecycleApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("lifecycle-api-owner@example.com", self.password)
        self.builder = _activate_user("lifecycle-api-builder@example.com", self.password)
        self.employee = _activate_user("lifecycle-api-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Lifecycle API Org",
            slug="lifecycle-api-org",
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
        self.other_owner = _activate_user("lifecycle-api-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Lifecycle API Other",
            slug="lifecycle-api-other",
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

    def _url(self, action: str, application_id: str | None = None) -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{application_id or self.application_id}/{action}"
        )

    def _publish_configured_app(self) -> tuple[str, str, str]:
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
            self._url("publish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(published.status_code, 200, published.content)
        bind_tenant(self.organization)
        entity_row = Entity.objects.get(pk=entity_id)
        self.assertIsNotNone(entity_row.active_version_id)
        return entity_id, field.json()["field"]["id"], str(entity_row.active_version_id)

    def _create_record(self, entity_id: str, field_id: str, schema_version_id: str):
        return self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{entity_id}/records",
            {"schemaVersionId": schema_version_id, "data": {field_id: "Paper"}},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )

    def test_unpublish_republish_and_archive_preserve_records_and_versions(self) -> None:
        entity_id, field_id, schema_version_id = self._publish_configured_app()
        created = self._create_record(entity_id, field_id, schema_version_id)
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        bind_tenant(self.organization)
        published_version_id = str(
            Application.objects.get(pk=self.application_id).active_version_id
        )
        unpublished = self.builder_client.post(
            self._url("unpublish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(unpublished.status_code, 200, unpublished.content)
        self.assertEqual(unpublished.json()["application"]["status"], "unpublished")
        self.assertEqual(
            unpublished.json()["application"]["activeVersionId"],
            published_version_id,
        )
        readable = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/records/{record_id}"
        )
        self.assertEqual(readable.status_code, 200, readable.content)
        listed = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/entities/{entity_id}/records"
        )
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(len(listed.json()["items"]), 1)
        queried = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{entity_id}/records/query",
            {},
            format="json",
        )
        self.assertEqual(queried.status_code, 200, queried.content)
        blocked = self._create_record(entity_id, field_id, schema_version_id)
        self.assertEqual(blocked.status_code, 400, blocked.content)
        self.assertEqual(blocked.json()["error"]["code"], "VALIDATION_FAILED")
        republished = self.builder_client.post(
            self._url("republish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(republished.status_code, 200, republished.content)
        self.assertEqual(republished.json()["application"]["status"], "published")
        self.assertEqual(republished.json()["version"]["id"], published_version_id)
        bind_tenant(self.organization)
        self.assertEqual(
            ApplicationVersion.objects.filter(application_id=self.application_id).count(),
            1,
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="application.unpublish",
                target_id=self.application_id,
            ).exists()
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="application.republish",
                target_id=self.application_id,
            ).exists()
        )
        archived = self.builder_client.post(
            self._url("archive"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(archived.status_code, 200, archived.content)
        self.assertEqual(archived.json()["application"]["status"], "archived")
        still_readable = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/records/{record_id}"
        )
        self.assertEqual(still_readable.status_code, 200, still_readable.content)
        blocked_after_archive = self._create_record(entity_id, field_id, schema_version_id)
        self.assertEqual(blocked_after_archive.status_code, 400, blocked_after_archive.content)
        bind_tenant(self.organization)
        application = Application.objects.get(pk=self.application_id)
        self.assertEqual(str(application.active_version_id), published_version_id)
        self.assertEqual(
            ApplicationVersion.objects.filter(application_id=self.application_id).count(),
            1,
        )

    def test_draft_change_after_unpublish_requires_new_publish(self) -> None:
        self._publish_configured_app()
        unpublished = self.builder_client.post(
            self._url("unpublish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(unpublished.status_code, 200, unpublished.content)
        renamed = self.builder_client.patch(
            (f"/api/v1/organizations/{self.organization.id}/applications/{self.application_id}"),
            {"expectedDraftRevision": self.draft_revision, "name": "Updated requests"},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.draft_revision = renamed.json()["application"]["draftRevision"]
        stale_republish = self.builder_client.post(
            self._url("republish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(stale_republish.status_code, 400, stale_republish.content)
        published = self.builder_client.post(
            self._url("publish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(published.status_code, 200, published.content)
        self.assertEqual(published.json()["version"]["sequence"], 2)
        self.assertEqual(published.json()["application"]["status"], "published")

    def test_invalid_lifecycle_transitions_and_authorization(self) -> None:
        draft_unpublish = self.builder_client.post(
            self._url("unpublish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(draft_unpublish.status_code, 400, draft_unpublish.content)
        owner = self.owner_client.post(
            self._url("archive"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(owner.status_code, 403, owner.content)
        employee = self.employee_client.post(
            self._url("unpublish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(employee.status_code, 403, employee.content)
        stale = self.builder_client.post(
            self._url("archive"),
            {"expectedDraftRevision": 99},
            format="json",
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()["error"]["code"], "DRAFT_REVISION_CONFLICT")
        missing = self.builder_client.post(
            self._url("archive", application_id=str(uuid4())),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(missing.status_code, 404, missing.content)
        foreign = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.other_org.id}/applications/"
                f"{self.application_id}/archive"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        anonymous = APIClient().post(
            self._url("archive"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(anonymous.status_code, 401, anonymous.content)
        bare = _csrf_client()
        _login(bare, self.builder.email, self.password)
        bare.credentials()
        csrf_denied = bare.post(
            self._url("archive"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(csrf_denied.status_code, 403, csrf_denied.content)
        archived = self.builder_client.post(
            self._url("archive"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(archived.status_code, 200, archived.content)
        publish_archived = self.builder_client.post(
            self._url("publish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(publish_archived.status_code, 400, publish_archived.content)
        republish_archived = self.builder_client.post(
            self._url("republish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(republish_archived.status_code, 400, republish_archived.content)

from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application, ApplicationVersion
from entities.models import Entity
from identity.models import User
from records.models import EntityRecord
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


class ApplicationPublicationBehaviorTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("publication-owner@example.com", self.password)
        self.builder = _activate_user("publication-builder@example.com", self.password)
        self.employee = _activate_user("publication-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Publication Org",
            slug="publication-org",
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
        self.other_owner = _activate_user("publication-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Publication Other",
            slug="publication-other",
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

    def _url(self, action: str) -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/{action}"
        )

    def _publish_title(self) -> tuple[str, str, str, str]:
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
                "required": True,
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

    def _create_record(self, entity_id: str, schema_version_id: str, data: dict) -> object:
        return self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{entity_id}/records",
            {"schemaVersionId": schema_version_id, "data": data},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )

    def test_invalid_references_cannot_replace_the_live_published_version(self) -> None:
        entity_id, field_id, schema_id, version_id = self._publish_title()
        created = self._create_record(entity_id, schema_id, {field_id: "Paper"})
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
        choice = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities/{entity_id}/fields"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Priority",
                "fieldType": "dropdown",
            },
            format="json",
        )
        self.assertEqual(choice.status_code, 201, choice.content)
        self.draft_revision = choice.json()["draftRevision"]
        blocked = self.builder_client.post(
            self._url("publish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(blocked.status_code, 400, blocked.content)
        self.assertEqual(blocked.json()["error"]["code"], "DRAFT_INVALID")
        self.assertIn(
            "CHOICE_OPTIONS_REQUIRED",
            {issue["code"] for issue in blocked.json()["error"]["issues"]},
        )
        nav = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/navigation"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Requests",
                "targetEntityId": entity_id,
                "targetViewId": str(uuid4()),
            },
            format="json",
        )
        self.assertEqual(nav.status_code, 201, nav.content)
        self.draft_revision = nav.json()["draftRevision"]
        view_blocked = self.builder_client.post(
            self._url("publish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(view_blocked.status_code, 400, view_blocked.content)
        self.assertIn(
            "NAVIGATION_VIEW_MISSING",
            {issue["code"] for issue in view_blocked.json()["error"]["issues"]},
        )
        bind_tenant(self.organization)
        application = Application.objects.get(pk=self.application_id)
        self.assertEqual(str(application.active_version_id), version_id)
        self.assertEqual(ApplicationVersion.objects.filter(application=application).count(), 1)
        readable = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/records/{record_id}"
        )
        self.assertEqual(readable.status_code, 200, readable.content)
        self.assertEqual(readable.json()["record"]["data"][field_id], "Paper")

    def test_draft_fields_stay_hidden_from_live_record_writes(self) -> None:
        entity_id, field_id, schema_id, _version_id = self._publish_title()
        created = self._create_record(entity_id, schema_id, {field_id: "Paper"})
        self.assertEqual(created.status_code, 201, created.content)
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
        preview = self.builder_client.get(self._url("preview"))
        self.assertEqual(preview.status_code, 200, preview.content)
        preview_fields = {field["id"] for field in preview.json()["entities"][0]["fields"]}
        self.assertIn(notes_id, preview_fields)
        employee_preview = self.employee_client.get(self._url("preview"))
        self.assertEqual(employee_preview.status_code, 403, employee_preview.content)
        employee_fields = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/entities/{entity_id}/fields"
        )
        self.assertEqual(employee_fields.status_code, 403, employee_fields.content)
        leaked = self._create_record(
            entity_id,
            schema_id,
            {field_id: "Live", notes_id: "Draft only"},
        )
        self.assertEqual(leaked.status_code, 400, leaked.content)
        still_live = self._create_record(entity_id, schema_id, {field_id: "Still live"})
        self.assertEqual(still_live.status_code, 201, still_live.content)
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=created.json()["record"]["id"])
        self.assertEqual(stored.data[field_id], "Paper")
        self.assertNotIn(notes_id, stored.data)

    def test_existing_records_survive_draft_unpublish_and_compatible_rollback(self) -> None:
        entity_id, field_id, first_schema_id, first_version_id = self._publish_title()
        created = self._create_record(entity_id, first_schema_id, {field_id: "Paper"})
        self.assertEqual(created.status_code, 201, created.content)
        record_id = created.json()["record"]["id"]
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
        readable_after_draft = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/records/{record_id}"
        )
        self.assertEqual(readable_after_draft.status_code, 200, readable_after_draft.content)
        self.assertEqual(readable_after_draft.json()["record"]["data"][field_id], "Paper")
        unpublished = self.builder_client.post(
            self._url("unpublish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(unpublished.status_code, 200, unpublished.content)
        blocked_write = self._create_record(
            entity_id,
            first_schema_id,
            {field_id: "After unpublish"},
        )
        self.assertEqual(blocked_write.status_code, 400, blocked_write.content)
        still_readable = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/records/{record_id}"
        )
        self.assertEqual(still_readable.status_code, 200, still_readable.content)
        second = self.builder_client.post(
            self._url("publish"),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(second.status_code, 200, second.content)
        bind_tenant(self.organization)
        second_schema_id = str(Entity.objects.get(pk=entity_id).active_version_id)
        rolled = self.builder_client.post(
            self._url("rollback"),
            {"expectedDraftRevision": self.draft_revision, "versionId": first_version_id},
            format="json",
        )
        self.assertEqual(rolled.status_code, 200, rolled.content)
        stale_schema = self._create_record(
            entity_id,
            second_schema_id,
            {field_id: "Wrong schema"},
        )
        self.assertEqual(stale_schema.status_code, 409, stale_schema.content)
        self.assertEqual(stale_schema.json()["error"]["code"], "SCHEMA_VERSION_CONFLICT")
        restored = self._create_record(entity_id, first_schema_id, {field_id: "Restored"})
        self.assertEqual(restored.status_code, 201, restored.content)
        bind_tenant(self.organization)
        original = EntityRecord.objects.get(pk=record_id)
        self.assertEqual(original.data[field_id], "Paper")
        self.assertEqual(str(original.schema_version_id), first_schema_id)
        application = Application.objects.get(pk=self.application_id)
        self.assertEqual(str(application.active_version_id), first_version_id)

    def test_publication_actions_require_grants_and_hide_foreign_apps(self) -> None:
        _entity_id, _field_id, _schema_id, version_id = self._publish_title()
        payload = {"expectedDraftRevision": self.draft_revision}
        for action in ("publish", "unpublish", "republish", "archive"):
            employee = self.employee_client.post(self._url(action), payload, format="json")
            self.assertEqual(employee.status_code, 403, employee.content)
            owner = self.owner_client.post(self._url(action), payload, format="json")
            self.assertEqual(owner.status_code, 403, owner.content)
        rollback = self.employee_client.post(
            self._url("rollback"),
            {**payload, "versionId": version_id},
            format="json",
        )
        self.assertEqual(rollback.status_code, 403, rollback.content)
        for action in ("preview", "versions"):
            employee = self.employee_client.get(self._url(action))
            self.assertEqual(employee.status_code, 403, employee.content)
        missing = self.builder_client.post(
            (f"/api/v1/organizations/{self.organization.id}/applications/{uuid4()}/publish"),
            payload,
            format="json",
        )
        self.assertEqual(missing.status_code, 404, missing.content)
        foreign = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.other_org.id}/applications/"
                f"{self.application_id}/rollback"
            ),
            {**payload, "versionId": version_id},
            format="json",
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        anonymous = APIClient().post(self._url("publish"), payload, format="json")
        self.assertEqual(anonymous.status_code, 401, anonymous.content)

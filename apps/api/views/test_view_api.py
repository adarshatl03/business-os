from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from entities.models import EntityField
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


class ViewApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("view-api-owner@example.com", self.password)
        self.builder = _activate_user("view-api-builder@example.com", self.password)
        self.employee = _activate_user("view-api-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="View API Org",
            slug="view-api-org",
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
        revoked = self.owner_client.delete(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{self.builder_membership.id}/roles/employee",
            format="json",
        )
        self.assertEqual(revoked.status_code, 200, revoked.content)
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
        attached = self.builder_client.post(
            self._entities_url(),
            {"expectedDraftRevision": 1, "name": "Purchase request"},
            format="json",
        )
        self.assertEqual(attached.status_code, 201, attached.content)
        self.entity_id = attached.json()["entity"]["id"]
        self.draft_revision = attached.json()["draftRevision"]
        field = self.builder_client.post(
            self._fields_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Title",
                "fieldType": "text",
            },
            format="json",
        )
        self.assertEqual(field.status_code, 201, field.content)
        self.field_id = field.json()["field"]["id"]
        self.draft_revision = field.json()["draftRevision"]
        self.other_owner = _activate_user("view-api-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="View API Other",
            slug="view-api-other",
        )

    def _entities_url(self, suffix: str = "") -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/entities{suffix}"
        )

    def _fields_url(self, suffix: str = "") -> str:
        return self._entities_url(f"/{self.entity_id}/fields{suffix}")

    def _views_url(self, suffix: str = "") -> str:
        return self._entities_url(f"/{self.entity_id}/views{suffix}")

    def _view_url(self, view_id: str, suffix: str = "") -> str:
        return (
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/views/{view_id}{suffix}"
        )

    def test_builder_creates_updates_and_previews_draft_view(self) -> None:
        listed = self.builder_client.get(self._views_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(listed.json()["views"], [])

        created = self.builder_client.post(
            self._views_url(),
            {"expectedDraftRevision": self.draft_revision, "name": "Open requests"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        view = created.json()["view"]
        self.assertEqual(view["alias"], "open-requests")
        self.assertEqual(view["draftRevision"], 1)
        self.assertEqual(view["draftDefinition"]["columns"][0]["fieldId"], self.field_id)
        self.assertEqual(created.json()["draftRevision"], self.draft_revision + 1)
        self.draft_revision = created.json()["draftRevision"]

        preview = self.builder_client.get(self._view_url(view["id"], "/preview"))
        self.assertEqual(preview.status_code, 200, preview.content)
        body = preview.json()
        self.assertEqual(body["source"], "draft")
        self.assertFalse(body["liveRecords"])
        self.assertEqual(body["lookups"], {})
        self.assertEqual(len(body["rows"]), 2)
        self.assertEqual(body["rows"][0]["data"][self.field_id], "Sample text")
        self.assertNotIn("recordVersion", body["rows"][0])

        renamed = view["draftDefinition"]
        renamed["name"] = "Intake requests"
        renamed["columns"][0]["label"] = "Request title"
        saved = self.builder_client.patch(
            self._view_url(view["id"]),
            {"expectedDraftRevision": view["draftRevision"], "definition": renamed},
            format="json",
        )
        self.assertEqual(saved.status_code, 200, saved.content)
        self.assertEqual(saved.json()["view"]["name"], "Intake requests")
        self.assertEqual(saved.json()["view"]["alias"], "open-requests")
        self.assertEqual(saved.json()["view"]["draftRevision"], 2)
        self.assertEqual(saved.json()["draftRevision"], self.draft_revision + 1)
        self.draft_revision = saved.json()["draftRevision"]

        duplicate = self.builder_client.post(
            self._views_url(),
            {
                "expectedDraftRevision": self.draft_revision,
                "name": "Open requests",
                "alias": "open-requests",
            },
            format="json",
        )
        self.assertEqual(duplicate.status_code, 409, duplicate.content)
        self.assertEqual(duplicate.json()["error"]["code"], "UNIQUE_CONFLICT")

        stale = self.builder_client.patch(
            self._view_url(view["id"]),
            {"expectedDraftRevision": 1, "definition": renamed},
            format="json",
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()["error"]["code"], "DRAFT_REVISION_CONFLICT")

        invalid = dict(saved.json()["view"]["draftDefinition"])
        invalid["kind"] = "kanban"
        rejected = self.builder_client.patch(
            self._view_url(view["id"]),
            {
                "expectedDraftRevision": saved.json()["view"]["draftRevision"],
                "definition": invalid,
            },
            format="json",
        )
        self.assertEqual(rejected.status_code, 400, rejected.content)
        self.assertEqual(rejected.json()["error"]["code"], "VALIDATION_FAILED")

        unknown = dict(saved.json()["view"]["draftDefinition"])
        unknown["columns"] = [{"fieldId": str(uuid4()), "label": "Missing"}]
        missing_field = self.builder_client.patch(
            self._view_url(view["id"]),
            {
                "expectedDraftRevision": saved.json()["view"]["draftRevision"],
                "definition": unknown,
            },
            format="json",
        )
        self.assertEqual(missing_field.status_code, 400, missing_field.content)
        self.assertNotIn(unknown["columns"][0]["fieldId"], missing_field.content.decode())

        bind_tenant(self.organization)
        self.assertEqual(EntityRecord.objects.filter(entity_id=self.entity_id).count(), 0)

    def test_draft_preview_does_not_change_published_runtime(self) -> None:
        created = self.builder_client.post(
            self._views_url(),
            {"expectedDraftRevision": self.draft_revision, "name": "Open requests"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        view_id = created.json()["view"]["id"]
        self.draft_revision = created.json()["draftRevision"]
        nav = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/navigation"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Open requests",
                "targetViewId": view_id,
            },
            format="json",
        )
        self.assertEqual(nav.status_code, 201, nav.content)
        self.draft_revision = nav.json()["draftRevision"]
        published = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/publish"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(published.status_code, 200, published.content)
        runtime = self.employee_client.get(self._view_url(view_id, "/runtime"))
        self.assertEqual(runtime.status_code, 200, runtime.content)
        self.assertEqual(runtime.json()["name"], "Open requests")

        detail = self.builder_client.get(self._view_url(view_id))
        definition = detail.json()["view"]["draftDefinition"]
        definition["name"] = "Draft only"
        saved = self.builder_client.patch(
            self._view_url(view_id),
            {
                "expectedDraftRevision": detail.json()["view"]["draftRevision"],
                "definition": definition,
            },
            format="json",
        )
        self.assertEqual(saved.status_code, 200, saved.content)
        preview = self.builder_client.get(self._view_url(view_id, "/preview"))
        self.assertEqual(preview.status_code, 200, preview.content)
        self.assertEqual(preview.json()["definition"]["name"], "Draft only")
        unchanged = self.employee_client.get(self._view_url(view_id, "/runtime"))
        self.assertEqual(unchanged.status_code, 200, unchanged.content)
        self.assertEqual(unchanged.json()["name"], "Open requests")
        builder_runtime = self.builder_client.get(self._view_url(view_id, "/runtime"))
        self.assertEqual(builder_runtime.status_code, 403, builder_runtime.content)

    def test_view_configuration_denies_non_builders_and_foreign_tenants(self) -> None:
        created = self.builder_client.post(
            self._views_url(),
            {"expectedDraftRevision": self.draft_revision, "name": "Open requests"},
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        view_id = created.json()["view"]["id"]
        owner_denied = self.owner_client.get(self._views_url())
        self.assertEqual(owner_denied.status_code, 403)
        employee_denied = self.employee_client.patch(
            self._view_url(view_id),
            {
                "expectedDraftRevision": 1,
                "definition": created.json()["view"]["draftDefinition"],
            },
            format="json",
        )
        self.assertEqual(employee_denied.status_code, 403)
        foreign = self.builder_client.get(
            f"/api/v1/organizations/{self.other_org.id}/applications/"
            f"{self.application_id}/entities/{self.entity_id}/views"
        )
        self.assertEqual(foreign.status_code, 404)
        anonymous = APIClient().get(self._views_url())
        self.assertEqual(anonymous.status_code, 401)
        csrf_headers = dict(self.builder_client._credentials)
        self.builder_client.credentials()
        no_csrf = self.builder_client.post(
            self._views_url(),
            {
                "expectedDraftRevision": created.json()["draftRevision"],
                "name": "Second",
            },
            format="json",
        )
        self.builder_client.credentials(**csrf_headers)
        self.assertEqual(no_csrf.status_code, 403, no_csrf.content)

        bind_tenant(self.organization)
        field = EntityField.objects.get(pk=self.field_id)
        field.status = EntityField.Status.ARCHIVED
        field.save(update_fields=["status", "updated_at"])
        stale_preview = self.builder_client.get(self._view_url(view_id, "/preview"))
        self.assertEqual(stale_preview.status_code, 400, stale_preview.content)
        self.assertNotIn(self.field_id, stale_preview.content.decode())
        self.assertIn(
            "View is incompatible with the current schema.",
            stale_preview.content.decode(),
        )

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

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


class ApplicationRuntimeApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("runtime-api-owner@example.com", self.password)
        self.builder = _activate_user("runtime-api-builder@example.com", self.password)
        self.employee = _activate_user("runtime-api-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Runtime API Org",
            slug="runtime-api-org",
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
        self.other_owner = _activate_user("runtime-api-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Runtime API Other",
            slug="runtime-api-other",
        )

    def _publish_ready_app(self) -> str:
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
        navigation = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/navigation"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Requests",
                "targetEntityId": entity_id,
            },
            format="json",
        )
        self.assertEqual(navigation.status_code, 201, navigation.content)
        self.draft_revision = navigation.json()["draftRevision"]
        published = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/publish"
            ),
            {"expectedDraftRevision": self.draft_revision},
            format="json",
        )
        self.assertEqual(published.status_code, 200, published.content)
        self.draft_revision = published.json()["application"]["draftRevision"]
        return entity_id

    def test_runtime_lists_published_apps_and_ignores_later_draft_navigation(self) -> None:
        listed_before = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/runtime/applications"
        )
        self.assertEqual(listed_before.status_code, 200, listed_before.content)
        self.assertEqual(listed_before.json()["applications"], [])
        draft_runtime = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/runtime"
        )
        self.assertEqual(draft_runtime.status_code, 404, draft_runtime.content)

        entity_id = self._publish_ready_app()
        listed = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/runtime/applications"
        )
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(listed.json()["applications"][0]["id"], self.application_id)
        self.assertEqual(listed.json()["applications"][0]["name"], "Requests")
        runtime = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/runtime"
        )
        self.assertEqual(runtime.status_code, 200, runtime.content)
        payload = runtime.json()
        self.assertEqual(payload["name"], "Requests")
        self.assertEqual(payload["navigation"][0]["label"], "Requests")
        self.assertEqual(payload["navigation"][0]["entityId"], entity_id)
        self.assertNotIn("draftRevision", payload)

        renamed = self.builder_client.patch(
            (f"/api/v1/organizations/{self.organization.id}/applications/{self.application_id}"),
            {"expectedDraftRevision": self.draft_revision, "name": "Draft rename"},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        self.draft_revision = renamed.json()["application"]["draftRevision"]
        added = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/navigation"
            ),
            {
                "expectedDraftRevision": self.draft_revision,
                "label": "Draft only",
                "targetEntityId": entity_id,
            },
            format="json",
        )
        self.assertEqual(added.status_code, 201, added.content)
        frozen = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/runtime"
        )
        self.assertEqual(frozen.status_code, 200, frozen.content)
        self.assertEqual(frozen.json()["name"], "Requests")
        self.assertEqual([item["label"] for item in frozen.json()["navigation"]], ["Requests"])

        unpublished = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/unpublish"
            ),
            {"expectedDraftRevision": added.json()["draftRevision"]},
            format="json",
        )
        self.assertEqual(unpublished.status_code, 200, unpublished.content)
        hidden = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/runtime/applications"
        )
        self.assertEqual(hidden.json()["applications"], [])
        missing = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications/"
            f"{self.application_id}/runtime"
        )
        self.assertEqual(missing.status_code, 404, missing.content)

    def test_runtime_hides_foreign_and_anonymous_access(self) -> None:
        self._publish_ready_app()
        foreign = self.employee_client.get(
            f"/api/v1/organizations/{self.other_org.id}/applications/{self.application_id}/runtime"
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        anonymous = APIClient().get(
            f"/api/v1/organizations/{self.organization.id}/runtime/applications"
        )
        self.assertEqual(anonymous.status_code, 401, anonymous.content)
        owner_list = self.owner_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications"
        )
        self.assertEqual(owner_list.status_code, 403, owner_list.content)
        owner_runtime = self.owner_client.get(
            f"/api/v1/organizations/{self.organization.id}/runtime/applications"
        )
        self.assertEqual(owner_runtime.status_code, 200, owner_runtime.content)
        self.assertEqual(owner_runtime.json()["applications"][0]["id"], self.application_id)

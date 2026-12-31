from uuid import uuid4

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


class ApplicationVersionListApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("versions-api-owner@example.com", self.password)
        self.builder = _activate_user("versions-api-builder@example.com", self.password)
        self.employee = _activate_user("versions-api-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Versions API Org",
            slug="versions-api-org",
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
        self.other_owner = _activate_user("versions-api-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Versions API Other",
            slug="versions-api-other",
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

    def _versions_url(self, application_id: str | None = None, organization_id=None) -> str:
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}/applications/"
            f"{application_id or self.application_id}/versions"
        )

    def test_builder_lists_published_versions_without_rewriting_history(self) -> None:
        empty = self.builder_client.get(self._versions_url())
        self.assertEqual(empty.status_code, 200, empty.content)
        self.assertEqual(empty.json()["versions"], [])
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
        field = self.builder_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/applications/"
                f"{self.application_id}/entities/{entity.json()['entity']['id']}/fields"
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
        listed = self.builder_client.get(self._versions_url())
        self.assertEqual(listed.status_code, 200, listed.content)
        versions = listed.json()["versions"]
        self.assertEqual(len(versions), 1)
        self.assertEqual(versions[0]["id"], published.json()["version"]["id"])
        self.assertEqual(versions[0]["sequence"], 1)
        self.assertEqual(versions[0]["sourceDraftRevision"], self.draft_revision)
        renamed = self.builder_client.patch(
            (f"/api/v1/organizations/{self.organization.id}/applications/{self.application_id}"),
            {"expectedDraftRevision": self.draft_revision, "name": "Updated requests"},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200, renamed.content)
        still = self.builder_client.get(self._versions_url())
        self.assertEqual(still.status_code, 200, still.content)
        self.assertEqual(still.json()["versions"][0]["id"], versions[0]["id"])
        self.assertEqual(still.json()["versions"][0]["checksum"], versions[0]["checksum"])

    def test_version_history_requires_configure_and_hides_foreign_apps(self) -> None:
        employee = self.employee_client.get(self._versions_url())
        self.assertEqual(employee.status_code, 403, employee.content)
        owner = self.owner_client.get(self._versions_url())
        self.assertEqual(owner.status_code, 403, owner.content)
        missing = self.builder_client.get(self._versions_url(application_id=str(uuid4())))
        self.assertEqual(missing.status_code, 404, missing.content)
        foreign = self.builder_client.get(self._versions_url(organization_id=self.other_org.id))
        self.assertEqual(foreign.status_code, 404, foreign.content)
        anonymous = APIClient().get(self._versions_url())
        self.assertEqual(anonymous.status_code, 401, anonymous.content)

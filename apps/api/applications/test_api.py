from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from audit.models import AuditEvent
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


class ApplicationApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("app-api-owner@example.com", self.password)
        self.builder = _activate_user("app-api-builder@example.com", self.password)
        self.employee = _activate_user("app-api-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="App API Org",
            slug="app-api-org",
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
            f"/api/v1/organizations/{self.organization.id}/members/{self.builder_membership.id}/roles",
            {"roleKey": "builder"},
            format="json",
        )
        self.assertEqual(assigned.status_code, 200, assigned.content)
        self.builder_client = _csrf_client()
        _login(self.builder_client, self.builder.email, self.password)
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.other_owner = _activate_user("app-api-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="App API Other",
            slug="app-api-other",
        )

    def _create(self, **payload):  # type: ignore[no-untyped-def]
        body = {"name": "Requests", "description": "Intake", "icon": "inbox"}
        body.update(payload)
        return self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications",
            body,
            format="json",
        )

    def test_builder_creates_lists_reads_and_updates_draft_application(self) -> None:
        created = self._create()
        self.assertEqual(created.status_code, 201, created.content)
        application = created.json()["application"]
        self.assertEqual(application["name"], "Requests")
        self.assertEqual(application["slug"], "requests")
        self.assertEqual(application["status"], "draft")
        self.assertEqual(application["draftRevision"], 1)
        self.assertIsNone(application["activeVersionId"])
        self.assertEqual(application["organizationId"], str(self.organization.id))

        listed = self.builder_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications"
        )
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual(len(listed.json()["applications"]), 1)

        detail = self.builder_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications/{application['id']}"
        )
        self.assertEqual(detail.status_code, 200, detail.content)
        self.assertEqual(detail.json()["application"]["description"], "Intake")

        updated = self.builder_client.patch(
            f"/api/v1/organizations/{self.organization.id}/applications/{application['id']}",
            {
                "expectedDraftRevision": 1,
                "name": "Purchase requests",
                "description": "Updated",
                "icon": "cart",
            },
            format="json",
        )
        self.assertEqual(updated.status_code, 200, updated.content)
        self.assertEqual(updated.json()["application"]["name"], "Purchase requests")
        self.assertEqual(updated.json()["application"]["slug"], "requests")
        self.assertEqual(updated.json()["application"]["draftRevision"], 2)

        bind_tenant(self.organization)
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="application.create",
                target_id=application["id"],
            ).exists()
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="application.update",
                target_id=application["id"],
            ).exists()
        )

    def test_owner_and_employee_cannot_configure_applications(self) -> None:
        owner_denied = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications",
            {"name": "Owner app"},
            format="json",
        )
        self.assertEqual(owner_denied.status_code, 403)
        employee_denied = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications"
        )
        self.assertEqual(employee_denied.status_code, 403)

    def test_duplicate_slug_and_stale_draft_revision_conflict(self) -> None:
        first = self._create(slug="requests")
        self.assertEqual(first.status_code, 201, first.content)
        duplicate = self._create(name="Other", slug="requests")
        self.assertEqual(duplicate.status_code, 409, duplicate.content)
        self.assertEqual(duplicate.json()["error"]["code"], "UNIQUE_CONFLICT")

        application_id = first.json()["application"]["id"]
        stale = self.builder_client.patch(
            f"/api/v1/organizations/{self.organization.id}/applications/{application_id}",
            {"expectedDraftRevision": 99, "name": "Stale"},
            format="json",
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()["error"]["code"], "DRAFT_REVISION_CONFLICT")
        bind_tenant(self.organization)
        stored = Application.objects.get(pk=application_id)
        self.assertEqual(stored.name, "Requests")
        self.assertEqual(stored.draft_revision, 1)

    def test_foreign_tenant_and_missing_application_are_hidden(self) -> None:
        created = self._create()
        application_id = created.json()["application"]["id"]
        foreign_org = self.builder_client.get(
            f"/api/v1/organizations/{self.other_org.id}/applications"
        )
        self.assertEqual(foreign_org.status_code, 404)
        missing = self.builder_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications/{uuid4()}"
        )
        self.assertEqual(missing.status_code, 404)
        guessed = self.builder_client.patch(
            f"/api/v1/organizations/{self.other_org.id}/applications/{application_id}",
            {"expectedDraftRevision": 1, "name": "Nope"},
            format="json",
        )
        self.assertEqual(guessed.status_code, 404)

    def test_malformed_payload_csrf_and_anonymous_are_rejected(self) -> None:
        anonymous = APIClient().get(f"/api/v1/organizations/{self.organization.id}/applications")
        self.assertEqual(anonymous.status_code, 401)
        self.assertEqual(anonymous.json()["error"]["code"], "AUTH_REQUIRED")

        invalid = self.builder_client.post(
            f"/api/v1/organizations/{self.organization.id}/applications",
            {"name": ""},
            format="json",
        )
        self.assertEqual(invalid.status_code, 400, invalid.content)
        self.assertEqual(invalid.json()["error"]["code"], "VALIDATION_FAILED")

        created = self._create()
        application_id = created.json()["application"]["id"]
        empty_patch = self.builder_client.patch(
            f"/api/v1/organizations/{self.organization.id}/applications/{application_id}",
            {"expectedDraftRevision": 1},
            format="json",
        )
        self.assertEqual(empty_patch.status_code, 400, empty_patch.content)

        bare = _csrf_client()
        _login(bare, self.builder.email, self.password)
        bare.credentials()
        csrf_denied = bare.post(
            f"/api/v1/organizations/{self.organization.id}/applications",
            {"name": "No CSRF"},
            format="json",
        )
        self.assertEqual(csrf_denied.status_code, 403)

    def test_closed_organization_rejects_application_writes(self) -> None:
        created = self._create()
        application_id = created.json()["application"]["id"]
        closed = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/close",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(closed.status_code, 200, closed.content)
        listed = self.builder_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications"
        )
        self.assertEqual(listed.status_code, 200, listed.content)
        denied = self.builder_client.patch(
            f"/api/v1/organizations/{self.organization.id}/applications/{application_id}",
            {"expectedDraftRevision": 1, "name": "Closed"},
            format="json",
        )
        self.assertEqual(denied.status_code, 403, denied.content)
        create_denied = self._create(name="After close")
        self.assertEqual(create_denied.status_code, 403, create_denied.content)

    def test_revoked_builder_loses_application_access(self) -> None:
        bind_tenant(self.organization)
        self.builder_membership.status = Membership.Status.REVOKED
        self.builder_membership.save(update_fields=["status", "updated_at"])
        denied = self.builder_client.get(
            f"/api/v1/organizations/{self.organization.id}/applications"
        )
        self.assertEqual(denied.status_code, 404)

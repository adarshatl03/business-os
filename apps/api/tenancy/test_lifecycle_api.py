from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from identity.models import User
from tenancy.models import Membership, Organization, OrganizationDeletionRequest, Workspace
from tenancy.services import mark_organization_deleted, suspend_organization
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


class OrganizationLifecycleApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("lifecycle-owner@example.com", self.password)
        self.member = _activate_user("lifecycle-member@example.com", self.password)
        self.stranger = _activate_user("lifecycle-stranger@example.com", self.password)
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        created = self.owner_client.post(
            "/api/v1/organizations",
            {"name": "Lifecycle Org", "slug": "lifecycle-org"},
            format="json",
        )
        self.organization_id = created.json()["organization"]["id"]
        bind_tenant(self.organization_id)
        Membership.objects.create(
            organization_id=self.organization_id,
            user=self.member,
            role=Membership.Role.MEMBER,
            status=Membership.Status.ACTIVE,
        )
        self.member_client = _csrf_client()
        _login(self.member_client, self.member.email, self.password)

    def _refresh_csrf(self, client: APIClient) -> None:
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])

    def test_owner_can_close_and_reopen_with_reauthentication(self) -> None:
        self._refresh_csrf(self.owner_client)
        closed = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/close",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(closed.status_code, 200)
        self.assertEqual(closed.json()["organization"]["status"], "closing")
        bind_tenant(self.organization_id)
        self.assertTrue(
            Membership.objects.filter(
                organization_id=self.organization_id,
                status=Membership.Status.ACTIVE,
            ).exists()
        )
        listed = self.owner_client.get("/api/v1/organizations")
        self.assertEqual(listed.json()["organizations"][0]["status"], "closing")
        detail = self.member_client.get(f"/api/v1/organizations/{self.organization_id}")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["organization"]["status"], "closing")
        self._refresh_csrf(self.owner_client)
        blocked = self.owner_client.patch(
            f"/api/v1/organizations/{self.organization_id}",
            {"name": "Closed Rename"},
            format="json",
        )
        self.assertEqual(blocked.status_code, 403)
        self._refresh_csrf(self.owner_client)
        reopened = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/reopen",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(reopened.status_code, 200)
        self.assertEqual(reopened.json()["organization"]["status"], "active")
        self._refresh_csrf(self.owner_client)
        renamed = self.owner_client.patch(
            f"/api/v1/organizations/{self.organization_id}",
            {"name": "Lifecycle Org Ltd"},
            format="json",
        )
        self.assertEqual(renamed.status_code, 200)

    def test_member_cannot_close_organization(self) -> None:
        self._refresh_csrf(self.member_client)
        response = self.member_client.post(
            f"/api/v1/organizations/{self.organization_id}/close",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        bind_tenant(self.organization_id)
        organization = Organization.objects.get(pk=self.organization_id)
        self.assertEqual(organization.status, Organization.Status.ACTIVE)

    def test_suspended_organization_is_readable_but_not_writable(self) -> None:
        bind_tenant(self.organization_id)
        organization = Organization.objects.get(pk=self.organization_id)
        suspend_organization(organization=organization)
        listed = self.owner_client.get("/api/v1/organizations")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["organizations"][0]["status"], "suspended")
        detail = self.member_client.get(f"/api/v1/organizations/{self.organization_id}")
        self.assertEqual(detail.status_code, 200)
        switched = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/switch",
            format="json",
        )
        self.assertEqual(switched.status_code, 200)
        self._refresh_csrf(self.owner_client)
        invited = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/invitations",
            {"email": "lifecycle-invitee@example.com"},
            format="json",
        )
        self.assertEqual(invited.status_code, 403)
        self._refresh_csrf(self.owner_client)
        closed = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/close",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(closed.status_code, 403)

    def test_deleted_organization_is_hidden(self) -> None:
        bind_tenant(self.organization_id)
        organization = Organization.objects.get(pk=self.organization_id)
        organization.status = Organization.Status.CLOSING
        organization.last_metadata_exported_at = timezone.now()
        organization.save(update_fields=["status", "last_metadata_exported_at", "updated_at"])
        OrganizationDeletionRequest.objects.create(
            organization=organization,
            requested_by=self.owner,
            status=OrganizationDeletionRequest.Status.PENDING,
        )
        mark_organization_deleted(organization=organization)
        listed = self.owner_client.get("/api/v1/organizations")
        self.assertEqual(listed.json()["organizations"], [])
        detail = self.owner_client.get(f"/api/v1/organizations/{self.organization_id}")
        self.assertEqual(detail.status_code, 404)
        stranger_client = _csrf_client()
        _login(stranger_client, self.stranger.email, self.password)
        foreign = stranger_client.get(f"/api/v1/organizations/{self.organization_id}")
        self.assertEqual(foreign.status_code, 404)

    def test_close_requires_password_and_hides_foreign_ids(self) -> None:
        self._refresh_csrf(self.owner_client)
        failed = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/close",
            {"password": "wrong-password"},
            format="json",
        )
        self.assertEqual(failed.status_code, 400)
        bind_tenant(self.organization_id)
        organization = Organization.objects.get(pk=self.organization_id)
        self.assertEqual(organization.status, Organization.Status.ACTIVE)
        stranger_client = _csrf_client()
        _login(stranger_client, self.stranger.email, self.password)
        hidden = stranger_client.post(
            f"/api/v1/organizations/{self.organization_id}/close",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(hidden.status_code, 404)

    def test_owner_export_requires_reauthentication_and_hides_foreign_ids(self) -> None:
        missing = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/export",
            format="json",
        )
        self.assertEqual(missing.status_code, 400)
        self._refresh_csrf(self.owner_client)
        failed = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/export",
            {"password": "wrong-password"},
            format="json",
        )
        self.assertEqual(failed.status_code, 400)
        self._refresh_csrf(self.member_client)
        forbidden = self.member_client.post(
            f"/api/v1/organizations/{self.organization_id}/export",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(forbidden.status_code, 403)
        self._refresh_csrf(self.owner_client)
        exported = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/export",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(exported.status_code, 200)
        payload = exported.json()
        self.assertEqual(payload["organization"]["id"], self.organization_id)
        self.assertEqual(
            [member["email"] for member in payload["members"]],
            ["lifecycle-member@example.com", "lifecycle-owner@example.com"],
        )
        self.assertTrue(payload["workspaces"])
        self.assertEqual(payload["records"], [])
        self.assertEqual(payload["files"], [])
        self.assertEqual(payload["attachments"], [])
        self.assertIn("records", payload["scope"])
        self.assertNotIn("token_digest", exported.content.decode())
        stranger_client = _csrf_client()
        _login(stranger_client, self.stranger.email, self.password)
        hidden = stranger_client.post(
            f"/api/v1/organizations/{self.organization_id}/export",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(hidden.status_code, 404)

    def test_export_and_deletion_request_require_csrf(self) -> None:
        self.owner_client.credentials()
        export = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/export",
            {"password": self.password},
            format="json",
        )
        deletion = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/deletion-requests",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(export.status_code, 403)
        self.assertEqual(deletion.status_code, 403)
        self._refresh_csrf(self.owner_client)

    def test_closing_organization_can_still_be_exported_by_the_owner(self) -> None:
        self._refresh_csrf(self.owner_client)
        closed = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/close",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(closed.status_code, 200)
        self._refresh_csrf(self.owner_client)
        exported = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/export",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(exported.status_code, 200)
        self.assertEqual(exported.json()["organization"]["status"], "closing")
        self.assertIsNotNone(exported.json()["organization"]["lastMetadataExportedAt"])

    def test_deletion_request_is_persisted_without_removing_rows(self) -> None:
        self._refresh_csrf(self.owner_client)
        active_request = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/deletion-requests",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(active_request.status_code, 403)
        self._refresh_csrf(self.owner_client)
        closed = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/close",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(closed.status_code, 200)
        self._refresh_csrf(self.owner_client)
        missing_export = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/deletion-requests",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(missing_export.status_code, 400)
        self._refresh_csrf(self.owner_client)
        exported = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/export",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(exported.status_code, 200)
        self._refresh_csrf(self.member_client)
        forbidden = self.member_client.post(
            f"/api/v1/organizations/{self.organization_id}/deletion-requests",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(forbidden.status_code, 403)
        stranger_client = _csrf_client()
        _login(stranger_client, self.stranger.email, self.password)
        hidden = stranger_client.post(
            f"/api/v1/organizations/{self.organization_id}/deletion-requests",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(hidden.status_code, 404)
        self._refresh_csrf(self.owner_client)
        created = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/deletion-requests",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        request_id = created.json()["deletionRequest"]["id"]
        self.assertEqual(created.json()["deletionRequest"]["status"], "pending")
        self.assertEqual(created.json()["organization"]["status"], "closing")
        self.assertEqual(created.json()["organization"]["pendingDeletionRequestId"], request_id)
        self._refresh_csrf(self.owner_client)
        duplicate = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/deletion-requests",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(duplicate.status_code, 409)
        bind_tenant(self.organization_id)
        self.assertTrue(Organization.objects.filter(pk=self.organization_id).exists())
        self.assertTrue(Workspace.objects.filter(organization_id=self.organization_id).exists())
        self.assertTrue(
            Membership.objects.filter(
                organization_id=self.organization_id,
                status=Membership.Status.ACTIVE,
            ).exists()
        )
        self.assertEqual(
            OrganizationDeletionRequest.objects.filter(
                organization_id=self.organization_id,
                status=OrganizationDeletionRequest.Status.PENDING,
            ).count(),
            1,
        )
        self._refresh_csrf(self.owner_client)
        reopened = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/reopen",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(reopened.status_code, 200)
        self.assertEqual(reopened.json()["organization"]["status"], "active")
        self.assertIsNone(reopened.json()["organization"]["pendingDeletionRequestId"])
        bind_tenant(self.organization_id)
        self.assertEqual(
            OrganizationDeletionRequest.objects.get(pk=request_id).status,
            OrganizationDeletionRequest.Status.CANCELLED,
        )

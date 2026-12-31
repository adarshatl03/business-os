from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from identity.models import User
from tenancy.models import Membership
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


class MemberApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        mail.outbox.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("settings-owner@example.com", self.password)
        self.member = _activate_user("settings-member@example.com", self.password)
        self.stranger = _activate_user("settings-stranger@example.com", self.password)
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        created = self.owner_client.post(
            "/api/v1/organizations",
            {"name": "Acme Tools", "slug": "acme-settings"},
            format="json",
        )
        self.organization_id = created.json()["organization"]["id"]
        csrf = self.owner_client.get("/api/v1/auth/csrf")
        self.owner_client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        invited = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/invitations",
            {"email": self.member.email},
            format="json",
        )
        self.member_client = _csrf_client()
        _login(self.member_client, self.member.email, self.password)
        accepted = self.member_client.post(
            f"/api/v1/invitations/{invited.json()['invitation']['id']}/accept",
            {"token": _token_from_outbox()},
            format="json",
        )
        self.assertEqual(accepted.status_code, 200)
        self.member_membership_id = accepted.json()["membership"]["id"]

    def test_member_can_read_settings_and_list_but_cannot_patch(self) -> None:
        detail = self.member_client.get(f"/api/v1/organizations/{self.organization_id}")
        members = self.member_client.get(f"/api/v1/organizations/{self.organization_id}/members")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(members.status_code, 200)
        self.assertEqual(len(members.json()["members"]), 2)
        csrf = self.member_client.get("/api/v1/auth/csrf")
        self.member_client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        patched = self.member_client.patch(
            f"/api/v1/organizations/{self.organization_id}",
            {"name": "Hijacked"},
            format="json",
        )
        self.assertEqual(patched.status_code, 403)

    def test_owner_can_update_settings_and_assign_roles(self) -> None:
        csrf = self.owner_client.get("/api/v1/auth/csrf")
        self.owner_client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        patched = self.owner_client.patch(
            f"/api/v1/organizations/{self.organization_id}",
            {"name": "Acme Tools Ltd", "timezone": "Asia/Kolkata"},
            format="json",
        )
        self.assertEqual(patched.status_code, 200)
        self.assertEqual(patched.json()["organization"]["name"], "Acme Tools Ltd")
        csrf = self.owner_client.get("/api/v1/auth/csrf")
        self.owner_client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        promoted = self.owner_client.patch(
            f"/api/v1/organizations/{self.organization_id}/members/{self.member_membership_id}",
            {"role": "owner"},
            format="json",
        )
        self.assertEqual(promoted.status_code, 200)
        self.assertEqual(promoted.json()["member"]["role"], "owner")

    def test_last_owner_cannot_be_demoted(self) -> None:
        bind_tenant(self.organization_id)
        owner_membership = Membership.objects.get(
            organization_id=self.organization_id,
            user=self.owner,
        )
        csrf = self.owner_client.get("/api/v1/auth/csrf")
        self.owner_client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        demoted = self.owner_client.patch(
            f"/api/v1/organizations/{self.organization_id}/members/{owner_membership.id}",
            {"role": "member"},
            format="json",
        )
        self.assertEqual(demoted.status_code, 400)
        bind_tenant(self.organization_id)
        owner_membership.refresh_from_db()
        self.assertEqual(owner_membership.role, Membership.Role.OWNER)

    def test_stranger_cannot_list_foreign_members(self) -> None:
        stranger_client = _csrf_client()
        _login(stranger_client, self.stranger.email, self.password)
        response = stranger_client.get(f"/api/v1/organizations/{self.organization_id}/members")
        self.assertEqual(response.status_code, 404)

    def test_owner_can_revoke_member_and_subsequent_access_is_denied(self) -> None:
        csrf = self.member_client.get("/api/v1/auth/csrf")
        self.member_client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        forbidden = self.member_client.delete(
            f"/api/v1/organizations/{self.organization_id}/members/{self.member_membership_id}",
        )
        self.assertEqual(forbidden.status_code, 403)
        csrf = self.owner_client.get("/api/v1/auth/csrf")
        self.owner_client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        self.owner_client.credentials()
        csrf_blocked = self.owner_client.delete(
            f"/api/v1/organizations/{self.organization_id}/members/{self.member_membership_id}",
        )
        self.assertEqual(csrf_blocked.status_code, 403)
        csrf = self.owner_client.get("/api/v1/auth/csrf")
        self.owner_client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        revoked = self.owner_client.delete(
            f"/api/v1/organizations/{self.organization_id}/members/{self.member_membership_id}",
        )
        self.assertEqual(revoked.status_code, 200)
        self.assertEqual(revoked.json()["member"]["status"], "revoked")
        members = self.owner_client.get(f"/api/v1/organizations/{self.organization_id}/members")
        self.assertEqual(
            [item["email"] for item in members.json()["members"]],
            [self.owner.email],
        )
        denied = self.member_client.get(f"/api/v1/organizations/{self.organization_id}")
        self.assertEqual(denied.status_code, 404)
        listed = self.member_client.get("/api/v1/organizations")
        self.assertEqual(listed.json()["organizations"], [])
        bind_tenant(self.organization_id)
        membership = Membership.objects.get(pk=self.member_membership_id)
        self.assertEqual(membership.status, Membership.Status.REVOKED)

    def test_last_owner_cannot_be_removed(self) -> None:
        bind_tenant(self.organization_id)
        owner_membership = Membership.objects.get(
            organization_id=self.organization_id,
            user=self.owner,
        )
        csrf = self.owner_client.get("/api/v1/auth/csrf")
        self.owner_client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        blocked = self.owner_client.delete(
            f"/api/v1/organizations/{self.organization_id}/members/{owner_membership.id}",
        )
        self.assertEqual(blocked.status_code, 400)
        bind_tenant(self.organization_id)
        owner_membership.refresh_from_db()
        self.assertEqual(owner_membership.status, Membership.Status.ACTIVE)
        self.assertEqual(owner_membership.role, Membership.Role.OWNER)

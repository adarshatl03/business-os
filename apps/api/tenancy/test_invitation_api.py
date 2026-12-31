from datetime import timedelta

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from identity.models import User
from identity.tokens import digest_token
from tenancy.models import Invitation, Membership, Organization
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


class InvitationApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        mail.outbox.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("owner@example.com", self.password)
        self.invitee = _activate_user("invitee@example.com", self.password)
        self.stranger = _activate_user("stranger@example.com", self.password)
        owner_client = _csrf_client()
        _login(owner_client, self.owner.email, self.password)
        created = owner_client.post(
            "/api/v1/organizations",
            {"name": "Acme Tools", "slug": "acme-tools"},
            format="json",
        )
        self.organization_id = created.json()["organization"]["id"]
        self.owner_client = owner_client

    def test_owner_can_invite_accept_and_replay_fails(self) -> None:
        invited = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/invitations",
            {"email": "  Invitee@Example.COM "},
            format="json",
        )
        self.assertEqual(invited.status_code, 201)
        invitation_id = invited.json()["invitation"]["id"]
        self.assertEqual(invited.json()["invitation"]["email"], "invitee@example.com")
        raw_token = _token_from_outbox()
        bind_tenant(self.organization_id)
        stored = Invitation.objects.get(pk=invitation_id)
        self.assertEqual(stored.token_digest, digest_token(raw_token))
        self.assertNotEqual(stored.token_digest, raw_token)

        invitee_client = _csrf_client()
        _login(invitee_client, self.invitee.email, self.password)
        accepted = invitee_client.post(
            f"/api/v1/invitations/{invitation_id}/accept",
            {"token": raw_token},
            format="json",
        )
        self.assertEqual(accepted.status_code, 200)
        self.assertEqual(accepted.json()["membership"]["role"], "member")
        bind_tenant(self.organization_id)
        self.assertTrue(
            Membership.objects.filter(
                organization_id=self.organization_id,
                user=self.invitee,
                status=Membership.Status.ACTIVE,
            ).exists()
        )

        csrf = invitee_client.get("/api/v1/auth/csrf")
        invitee_client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        replay = invitee_client.post(
            f"/api/v1/invitations/{invitation_id}/accept",
            {"token": raw_token},
            format="json",
        )
        self.assertEqual(replay.status_code, 400)

    def test_duplicate_pending_invitation_returns_conflict(self) -> None:
        first = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/invitations",
            {"email": "invitee@example.com"},
            format="json",
        )
        self.assertEqual(first.status_code, 201)
        csrf = self.owner_client.get("/api/v1/auth/csrf")
        self.owner_client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        duplicate = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/invitations",
            {"email": "invitee@example.com"},
            format="json",
        )
        self.assertEqual(duplicate.status_code, 409)
        self.assertEqual(duplicate.json()["error"]["code"], "UNIQUE_CONFLICT")
        bind_tenant(self.organization_id)
        self.assertEqual(Invitation.objects.filter(status=Invitation.Status.PENDING).count(), 1)

    def test_owner_can_list_pending_invitations_without_token_secrets(self) -> None:
        invited = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/invitations",
            {"email": "invitee@example.com", "role": "member"},
            format="json",
        )
        self.assertEqual(invited.status_code, 201)
        listed = self.owner_client.get(f"/api/v1/organizations/{self.organization_id}/invitations")
        self.assertEqual(listed.status_code, 200)
        invitations = listed.json()["invitations"]
        self.assertEqual(len(invitations), 1)
        self.assertEqual(invitations[0]["id"], invited.json()["invitation"]["id"])
        self.assertEqual(invitations[0]["email"], "invitee@example.com")
        self.assertEqual(invitations[0]["status"], "pending")
        encoded = listed.content.decode()
        self.assertNotIn("token", encoded.lower())
        self.assertNotIn("digest", encoded.lower())
        self.assertNotIn(_token_from_outbox(), encoded)

        member = _activate_user("member@example.com", self.password)
        bind_tenant(self.organization_id)
        Membership.objects.create(
            organization_id=self.organization_id,
            user=member,
            role=Membership.Role.MEMBER,
            status=Membership.Status.ACTIVE,
        )
        member_client = _csrf_client()
        _login(member_client, member.email, self.password)
        denied = member_client.get(f"/api/v1/organizations/{self.organization_id}/invitations")
        self.assertEqual(denied.status_code, 403)

        stranger_client = _csrf_client()
        _login(stranger_client, self.stranger.email, self.password)
        hidden = stranger_client.get(f"/api/v1/organizations/{self.organization_id}/invitations")
        self.assertEqual(hidden.status_code, 404)

        csrf = self.owner_client.get("/api/v1/auth/csrf")
        self.owner_client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        revoked = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/invitations/{invitations[0]['id']}/revoke",
            format="json",
        )
        self.assertEqual(revoked.status_code, 200)
        listed_after = self.owner_client.get(
            f"/api/v1/organizations/{self.organization_id}/invitations"
        )
        self.assertEqual(listed_after.json()["invitations"], [])

    def test_stranger_cannot_see_or_invite_into_foreign_organization(self) -> None:
        stranger_client = _csrf_client()
        _login(stranger_client, self.stranger.email, self.password)
        response = stranger_client.post(
            f"/api/v1/organizations/{self.organization_id}/invitations",
            {"email": "invitee@example.com"},
            format="json",
        )
        self.assertEqual(response.status_code, 404)
        bind_tenant(self.organization_id)
        self.assertEqual(Invitation.objects.count(), 0)

    def test_wrong_email_cannot_accept_invitation(self) -> None:
        invited = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/invitations",
            {"email": "invitee@example.com"},
            format="json",
        )
        invitation_id = invited.json()["invitation"]["id"]
        raw_token = _token_from_outbox()
        stranger_client = _csrf_client()
        _login(stranger_client, self.stranger.email, self.password)
        rejected = stranger_client.post(
            f"/api/v1/invitations/{invitation_id}/accept",
            {"token": raw_token},
            format="json",
        )
        self.assertEqual(rejected.status_code, 400)
        bind_tenant(self.organization_id)
        self.assertFalse(
            Membership.objects.filter(
                organization_id=self.organization_id,
                user=self.stranger,
            ).exists()
        )

    def test_revoked_and_expired_invitations_cannot_be_accepted(self) -> None:
        invited = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/invitations",
            {"email": "invitee@example.com"},
            format="json",
        )
        invitation_id = invited.json()["invitation"]["id"]
        raw_token = _token_from_outbox()
        csrf = self.owner_client.get("/api/v1/auth/csrf")
        self.owner_client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        revoked = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/invitations/{invitation_id}/revoke",
            format="json",
        )
        self.assertEqual(revoked.status_code, 200)
        self.assertEqual(revoked.json()["invitation"]["status"], "revoked")

        invitee_client = _csrf_client()
        _login(invitee_client, self.invitee.email, self.password)
        rejected = invitee_client.post(
            f"/api/v1/invitations/{invitation_id}/accept",
            {"token": raw_token},
            format="json",
        )
        self.assertEqual(rejected.status_code, 400)

        csrf = self.owner_client.get("/api/v1/auth/csrf")
        self.owner_client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        second = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/invitations",
            {"email": "invitee@example.com"},
            format="json",
        )
        self.assertEqual(second.status_code, 201)
        second_id = second.json()["invitation"]["id"]
        second_token = _token_from_outbox()
        bind_tenant(self.organization_id)
        Invitation.objects.filter(pk=second_id).update(
            created_at=timezone.now() - timedelta(days=8),
            expires_at=timezone.now() - timedelta(minutes=1),
        )
        csrf = invitee_client.get("/api/v1/auth/csrf")
        invitee_client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        expired = invitee_client.post(
            f"/api/v1/invitations/{second_id}/accept",
            {"token": second_token},
            format="json",
        )
        self.assertEqual(expired.status_code, 400)
        bind_tenant(self.organization_id)
        self.assertEqual(
            Invitation.objects.get(pk=second_id).status,
            Invitation.Status.EXPIRED,
        )
        self.assertFalse(
            Membership.objects.filter(
                organization_id=self.organization_id,
                user=self.invitee,
                status=Membership.Status.ACTIVE,
            ).exists()
        )
        self.assertEqual(Organization.objects.filter(pk=self.organization_id).count(), 1)

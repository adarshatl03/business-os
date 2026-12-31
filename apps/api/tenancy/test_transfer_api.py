from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from identity.models import User
from identity.totp import totp_code
from tenancy.models import Membership, Organization
from tenancy.testing import bind_tenant


def _csrf_client() -> APIClient:
    client = APIClient(enforce_csrf_checks=True)
    response = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=response.json()["csrfToken"])
    return client


def _activate_user(email: str, password: str, *, staff: bool = False) -> User:
    user = User.objects.create_user(email, password)
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.is_staff = staff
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


class TransferOwnerApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        mail.outbox.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("transfer-owner@example.com", self.password)
        self.member = _activate_user("transfer-member@example.com", self.password)
        self.stranger = _activate_user("transfer-stranger@example.com", self.password)
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        created = self.owner_client.post(
            "/api/v1/organizations",
            {"name": "Transfer Org", "slug": "transfer-org"},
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
        bind_tenant(self.organization_id)
        self.owner_membership_id = str(
            Membership.objects.get(organization_id=self.organization_id, user=self.owner).id
        )

    def _refresh_csrf(self, client: APIClient) -> None:
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])

    def test_owner_can_transfer_with_reauthentication(self) -> None:
        self._refresh_csrf(self.owner_client)
        transferred = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/transfer-owner",
            {"membershipId": self.member_membership_id, "password": self.password},
            format="json",
        )
        self.assertEqual(transferred.status_code, 200)
        self.assertEqual(transferred.json()["owner"]["email"], self.member.email)
        self.assertEqual(transferred.json()["previousOwner"]["role"], "member")
        bind_tenant(self.organization_id)
        owner_membership = Membership.objects.get(pk=self.owner_membership_id)
        member_membership = Membership.objects.get(pk=self.member_membership_id)
        self.assertEqual(owner_membership.role, Membership.Role.MEMBER)
        self.assertEqual(member_membership.role, Membership.Role.OWNER)
        organization = Organization.objects.get(pk=self.organization_id)
        self.assertGreaterEqual(organization.policy_revision, 2)
        self._refresh_csrf(self.owner_client)
        settings_patch = self.owner_client.patch(
            f"/api/v1/organizations/{self.organization_id}",
            {"name": "Should Fail"},
            format="json",
        )
        self.assertEqual(settings_patch.status_code, 403)
        self._refresh_csrf(self.owner_client)
        last_owner = self.owner_client.patch(
            f"/api/v1/organizations/{self.organization_id}/members/{self.member_membership_id}",
            {"role": "member"},
            format="json",
        )
        self.assertEqual(last_owner.status_code, 403)
        self._refresh_csrf(self.member_client)
        member_demote = self.member_client.patch(
            f"/api/v1/organizations/{self.organization_id}/members/{self.member_membership_id}",
            {"role": "member"},
            format="json",
        )
        self.assertEqual(member_demote.status_code, 400)

    def test_wrong_password_does_not_change_roles(self) -> None:
        self._refresh_csrf(self.owner_client)
        failed = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/transfer-owner",
            {"membershipId": self.member_membership_id, "password": "wrong-password"},
            format="json",
        )
        self.assertEqual(failed.status_code, 400)
        bind_tenant(self.organization_id)
        self.assertEqual(
            Membership.objects.get(pk=self.owner_membership_id).role,
            Membership.Role.OWNER,
        )
        self.assertEqual(
            Membership.objects.get(pk=self.member_membership_id).role,
            Membership.Role.MEMBER,
        )

    def test_member_cannot_transfer_ownership(self) -> None:
        self._refresh_csrf(self.member_client)
        response = self.member_client.post(
            f"/api/v1/organizations/{self.organization_id}/transfer-owner",
            {"membershipId": self.owner_membership_id, "password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        bind_tenant(self.organization_id)
        self.assertEqual(
            Membership.objects.get(pk=self.owner_membership_id).role,
            Membership.Role.OWNER,
        )

    def test_stranger_cannot_see_foreign_transfer(self) -> None:
        stranger_client = _csrf_client()
        _login(stranger_client, self.stranger.email, self.password)
        response = stranger_client.post(
            f"/api/v1/organizations/{self.organization_id}/transfer-owner",
            {"membershipId": self.member_membership_id, "password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, 404)

    def test_cannot_transfer_to_self_or_foreign_member(self) -> None:
        self._refresh_csrf(self.owner_client)
        self_transfer = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/transfer-owner",
            {"membershipId": self.owner_membership_id, "password": self.password},
            format="json",
        )
        self.assertEqual(self_transfer.status_code, 400)
        other_owner = _activate_user("other-owner@example.com", self.password)
        other_client = _csrf_client()
        _login(other_client, other_owner.email, self.password)
        other_org = other_client.post(
            "/api/v1/organizations",
            {"name": "Other Org", "slug": "other-transfer-org"},
            format="json",
        )
        bind_tenant(other_org.json()["organization"]["id"])
        foreign_membership = Membership.objects.get(
            organization_id=other_org.json()["organization"]["id"],
            user=other_owner,
        )
        self._refresh_csrf(self.owner_client)
        foreign = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/transfer-owner",
            {"membershipId": str(foreign_membership.id), "password": self.password},
            format="json",
        )
        self.assertEqual(foreign.status_code, 400)
        bind_tenant(self.organization_id)
        self.assertEqual(
            Membership.objects.get(pk=self.owner_membership_id).role,
            Membership.Role.OWNER,
        )

    def test_anonymous_and_missing_csrf_are_rejected(self) -> None:
        anonymous = APIClient()
        unauthenticated = anonymous.post(
            f"/api/v1/organizations/{self.organization_id}/transfer-owner",
            {"membershipId": self.member_membership_id, "password": self.password},
            format="json",
        )
        self.assertEqual(unauthenticated.status_code, 401)
        no_csrf = _csrf_client()
        _login(no_csrf, self.owner.email, self.password)
        no_csrf.credentials()
        missing = no_csrf.post(
            f"/api/v1/organizations/{self.organization_id}/transfer-owner",
            {"membershipId": self.member_membership_id, "password": self.password},
            format="json",
        )
        self.assertEqual(missing.status_code, 403)

    def test_mfa_owner_must_supply_code(self) -> None:
        staff = _activate_user("mfa-owner@example.com", self.password, staff=True)
        client = _csrf_client()
        login = client.post(
            "/api/v1/auth/login",
            {"email": staff.email, "password": self.password},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        enroll = client.post("/api/v1/auth/mfa/enroll", format="json")
        secret = enroll.json()["secret"]
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        confirm = client.post(
            "/api/v1/auth/mfa/confirm",
            {"code": totp_code(secret)},
            format="json",
        )
        self.assertEqual(confirm.status_code, 200)
        client.post("/api/v1/auth/logout", format="json")
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        pending = client.post(
            "/api/v1/auth/login",
            {"email": staff.email, "password": self.password},
            format="json",
        )
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        verified = client.post(
            "/api/v1/auth/mfa/verify",
            {"challenge": pending.json()["challenge"], "code": totp_code(secret)},
            format="json",
        )
        self.assertEqual(verified.status_code, 200)
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        created = client.post(
            "/api/v1/organizations",
            {"name": "MFA Org", "slug": "mfa-transfer-org"},
            format="json",
        )
        organization_id = created.json()["organization"]["id"]
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        invited = client.post(
            f"/api/v1/organizations/{organization_id}/invitations",
            {"email": self.member.email},
            format="json",
        )
        member_client = _csrf_client()
        _login(member_client, self.member.email, self.password)
        accepted = member_client.post(
            f"/api/v1/invitations/{invited.json()['invitation']['id']}/accept",
            {"token": _token_from_outbox()},
            format="json",
        )
        membership_id = accepted.json()["membership"]["id"]
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        missing_code = client.post(
            f"/api/v1/organizations/{organization_id}/transfer-owner",
            {"membershipId": membership_id, "password": self.password},
            format="json",
        )
        self.assertEqual(missing_code.status_code, 400)
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        transferred = client.post(
            f"/api/v1/organizations/{organization_id}/transfer-owner",
            {
                "membershipId": membership_id,
                "password": self.password,
                "totpCode": totp_code(secret),
            },
            format="json",
        )
        self.assertEqual(transferred.status_code, 200)
        self.assertEqual(transferred.json()["owner"]["email"], self.member.email)

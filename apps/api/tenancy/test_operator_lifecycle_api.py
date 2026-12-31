from uuid import uuid4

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


def _enroll_mfa(client: APIClient) -> str:
    enrolled = client.post("/api/v1/auth/mfa/enroll", format="json")
    if enrolled.status_code != 200:
        raise AssertionError(enrolled.content)
    secret = enrolled.json()["secret"]
    csrf = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
    confirmed = client.post(
        "/api/v1/auth/mfa/confirm",
        {"code": totp_code(secret)},
        format="json",
    )
    if confirmed.status_code != 200:
        raise AssertionError(confirmed.content)
    csrf = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
    return secret


def _login_with_mfa(client: APIClient, email: str, password: str, secret: str) -> None:
    pending = client.post(
        "/api/v1/auth/login",
        {"email": email, "password": password},
        format="json",
    )
    if pending.status_code != 200 or pending.json().get("status") != "mfa_required":
        raise AssertionError(pending.content)
    csrf = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
    verified = client.post(
        "/api/v1/auth/mfa/verify",
        {"challenge": pending.json()["challenge"], "code": totp_code(secret)},
        format="json",
    )
    if verified.status_code != 200:
        raise AssertionError(verified.content)
    csrf = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])


class OperatorLifecycleApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("suspend-owner@example.com", self.password)
        self.operator = _activate_user("suspend-operator@example.com", self.password, staff=True)
        self.owner_b = _activate_user("suspend-owner-b@example.com", self.password)
        self.owner_client = _csrf_client()
        self.operator_client = _csrf_client()
        self.owner_b_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        _login(self.operator_client, self.operator.email, self.password)
        self.operator_secret = _enroll_mfa(self.operator_client)
        _login(self.owner_b_client, self.owner_b.email, self.password)
        created = self.owner_client.post(
            "/api/v1/organizations",
            {"name": "Suspend Org", "slug": "suspend-org"},
            format="json",
        )
        created_b = self.owner_b_client.post(
            "/api/v1/organizations",
            {"name": "Other Org", "slug": "suspend-other-org"},
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created_b.status_code, 201)
        self.organization_id = created.json()["organization"]["id"]
        self.organization_b_id = created_b.json()["organization"]["id"]

    def _operator_reauth(self, password: str | None = None) -> dict[str, str]:
        return {
            "password": self.password if password is None else password,
            "totpCode": totp_code(self.operator_secret),
        }

    def test_operator_can_suspend_and_unsuspend_without_leaking_members(self) -> None:
        suspended = self.operator_client.post(
            f"/api/v1/operator/organizations/{self.organization_id}/suspend",
            self._operator_reauth(),
            format="json",
        )
        self.assertEqual(suspended.status_code, 200)
        self.assertEqual(suspended.json()["organization"]["status"], "suspended")
        self.assertNotIn("members", suspended.json())
        self.assertNotIn(self.owner.email, suspended.content.decode())
        bind_tenant(self.organization_id)
        organization = Organization.objects.get(pk=self.organization_id)
        self.assertEqual(organization.status, Organization.Status.SUSPENDED)

        invited = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/invitations",
            {"email": "blocked@example.com"},
            format="json",
        )
        self.assertEqual(invited.status_code, 403)

        unsuspended = self.operator_client.post(
            f"/api/v1/operator/organizations/{self.organization_id}/unsuspend",
            self._operator_reauth(),
            format="json",
        )
        self.assertEqual(unsuspended.status_code, 200)
        self.assertEqual(unsuspended.json()["organization"]["status"], "active")
        invited_again = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/invitations",
            {"email": "allowed@example.com"},
            format="json",
        )
        self.assertEqual(invited_again.status_code, 201)

        bind_tenant(self.organization_b_id)
        other = Organization.objects.get(pk=self.organization_b_id)
        self.assertEqual(other.status, Organization.Status.ACTIVE)

    def test_tenant_owner_cannot_use_operator_suspend(self) -> None:
        denied = self.owner_client.post(
            f"/api/v1/operator/organizations/{self.organization_id}/suspend",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.json()["error"]["code"], "FORBIDDEN")
        bind_tenant(self.organization_id)
        organization = Organization.objects.get(pk=self.organization_id)
        self.assertEqual(organization.status, Organization.Status.ACTIVE)

    def test_operator_suspend_hides_unknown_ids_and_requires_csrf_and_password(self) -> None:
        guessed = self.operator_client.post(
            f"/api/v1/operator/organizations/{uuid4()}/suspend",
            self._operator_reauth(),
            format="json",
        )
        self.assertEqual(guessed.status_code, 404)

        bad_password = self.operator_client.post(
            f"/api/v1/operator/organizations/{self.organization_id}/suspend",
            self._operator_reauth("wrong-password"),
            format="json",
        )
        self.assertEqual(bad_password.status_code, 400)

        missing_csrf_client = _csrf_client()
        _login_with_mfa(
            missing_csrf_client,
            self.operator.email,
            self.password,
            self.operator_secret,
        )
        missing_csrf_client.credentials()
        missing_csrf = missing_csrf_client.post(
            f"/api/v1/operator/organizations/{self.organization_id}/suspend",
            self._operator_reauth(),
            format="json",
        )
        self.assertEqual(missing_csrf.status_code, 403)

        anonymous = APIClient(enforce_csrf_checks=True)
        csrf = anonymous.get("/api/v1/auth/csrf")
        anonymous.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        unauthenticated = anonymous.post(
            f"/api/v1/operator/organizations/{self.organization_id}/suspend",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(unauthenticated.status_code, 401)

        bind_tenant(self.organization_id)
        organization = Organization.objects.get(pk=self.organization_id)
        self.assertEqual(organization.status, Organization.Status.ACTIVE)
        self.assertEqual(
            Membership.objects.filter(organization=organization, user=self.operator).count(),
            0,
        )

    def test_operator_mark_deleted_requires_pending_request_and_hides_the_tenant(self) -> None:
        closed = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/close",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(closed.status_code, 200)
        premature = self.operator_client.post(
            f"/api/v1/operator/organizations/{self.organization_id}/mark-deleted",
            self._operator_reauth(),
            format="json",
        )
        self.assertEqual(premature.status_code, 400)

        exported = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/export",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(exported.status_code, 200)
        requested = self.owner_client.post(
            f"/api/v1/organizations/{self.organization_id}/deletion-requests",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(requested.status_code, 201)

        marked = self.operator_client.post(
            f"/api/v1/operator/organizations/{self.organization_id}/mark-deleted",
            self._operator_reauth(),
            format="json",
        )
        self.assertEqual(marked.status_code, 200)
        self.assertEqual(marked.json()["organization"]["status"], "deleted")
        hidden = self.owner_client.get(f"/api/v1/organizations/{self.organization_id}")
        self.assertEqual(hidden.status_code, 404)
        bind_tenant(self.organization_id)
        organization = Organization.objects.get(pk=self.organization_id)
        self.assertEqual(organization.status, Organization.Status.DELETED)
        self.assertEqual(organization.name, "Suspend Org")
        other = self.owner_b_client.get(f"/api/v1/organizations/{self.organization_b_id}")
        self.assertEqual(other.status_code, 200)
        self.assertEqual(other.json()["organization"]["id"], self.organization_b_id)
        self.assertEqual(other.json()["organization"]["status"], "active")
        self.assertNotIn(self.organization_id, other.content.decode())
        listed_b = self.owner_b_client.get("/api/v1/organizations")
        self.assertEqual(
            [item["id"] for item in listed_b.json()["organizations"]],
            [self.organization_b_id],
        )

    def test_unenrolled_operator_cannot_suspend(self) -> None:
        staff = _activate_user("unenrolled-operator@example.com", self.password, staff=True)
        client = _csrf_client()
        _login(client, staff.email, self.password)
        blocked = client.post(
            f"/api/v1/operator/organizations/{self.organization_id}/suspend",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.json()["error"]["code"], "MFA_ENROLLMENT_REQUIRED")
        bind_tenant(self.organization_id)
        organization = Organization.objects.get(pk=self.organization_id)
        self.assertEqual(organization.status, Organization.Status.ACTIVE)

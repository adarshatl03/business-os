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


class TenantSwitchApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("switch-owner@example.com", self.password)
        self.stranger = _activate_user("switch-stranger@example.com", self.password)
        self.client = _csrf_client()
        _login(self.client, self.owner.email, self.password)
        first = self.client.post(
            "/api/v1/organizations",
            {"name": "First Org", "slug": "first-org"},
            format="json",
        )
        csrf = self.client.get("/api/v1/auth/csrf")
        self.client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        second = self.client.post(
            "/api/v1/organizations",
            {"name": "Second Org", "slug": "second-org"},
            format="json",
        )
        self.first_id = first.json()["organization"]["id"]
        self.second_id = second.json()["organization"]["id"]

    def test_switch_sets_session_and_current_resolves_membership(self) -> None:
        csrf = self.client.get("/api/v1/auth/csrf")
        self.client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        switched = self.client.post(
            f"/api/v1/organizations/{self.second_id}/switch",
            format="json",
        )
        self.assertEqual(switched.status_code, 200)
        self.assertEqual(switched.json()["organization"]["id"], self.second_id)
        current = self.client.get("/api/v1/organizations/current")
        self.assertEqual(current.status_code, 200)
        self.assertEqual(current.json()["organization"]["slug"], "second-org")
        self.assertEqual(current.json()["membership"]["role"], "owner")

    def test_untrusted_header_cannot_select_foreign_organization(self) -> None:
        stranger_client = _csrf_client()
        _login(stranger_client, self.stranger.email, self.password)
        created = stranger_client.post(
            "/api/v1/organizations",
            {"name": "Stranger Org", "slug": "stranger-org"},
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        foreign = stranger_client.get(
            "/api/v1/organizations/current",
            HTTP_X_ORGANIZATION_ID=self.first_id,
        )
        self.assertEqual(foreign.status_code, 404)
        switched = stranger_client.post(
            f"/api/v1/organizations/{self.first_id}/switch",
            format="json",
        )
        self.assertEqual(switched.status_code, 404)

    def test_mismatched_header_and_session_are_rejected(self) -> None:
        csrf = self.client.get("/api/v1/auth/csrf")
        self.client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        switched = self.client.post(
            f"/api/v1/organizations/{self.first_id}/switch",
            format="json",
        )
        self.assertEqual(switched.status_code, 200)
        mismatched = self.client.get(
            "/api/v1/organizations/current",
            HTTP_X_ORGANIZATION_ID=self.second_id,
        )
        self.assertEqual(mismatched.status_code, 400)
        self.assertEqual(mismatched.json()["error"]["code"], "TENANT_CONTEXT_INVALID")

    def test_revoked_membership_clears_current_organization(self) -> None:
        csrf = self.client.get("/api/v1/auth/csrf")
        self.client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        switched = self.client.post(
            f"/api/v1/organizations/{self.first_id}/switch",
            format="json",
        )
        self.assertEqual(switched.status_code, 200)
        bind_tenant(self.first_id)
        Membership.objects.filter(
            organization_id=self.first_id,
            user=self.owner,
        ).update(status=Membership.Status.REVOKED)
        current = self.client.get("/api/v1/organizations/current")
        self.assertEqual(current.status_code, 404)
        listed = self.client.get("/api/v1/organizations")
        self.assertEqual(
            [item["id"] for item in listed.json()["organizations"]],
            [self.second_id],
        )

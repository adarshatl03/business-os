from concurrent.futures import ThreadPoolExecutor

from django.core.cache import cache
from django.db import connections
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from identity.models import User
from tenancy.db_roles import owner_connect
from tenancy.models import Membership, Organization, Workspace
from tenancy.testing import bind_tenant, bind_user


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


class OrganizationApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("owner@example.com", self.password)
        self.other = _activate_user("other@example.com", self.password)

    def test_anonymous_organization_access_is_rejected(self) -> None:
        client = _csrf_client()
        listed = client.get("/api/v1/organizations")
        created = client.post(
            "/api/v1/organizations",
            {"name": "Acme Tools", "slug": "acme-tools"},
            format="json",
        )
        self.assertEqual(listed.status_code, 401)
        self.assertEqual(created.status_code, 401)

    def test_create_requires_csrf(self) -> None:
        session_client = _csrf_client()
        _login(session_client, self.owner.email, self.password)
        client = APIClient(enforce_csrf_checks=True)
        client.cookies = session_client.cookies
        response = client.post(
            "/api/v1/organizations",
            {"name": "Acme Tools", "slug": "acme-tools"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)
        bind_user(self.owner.id)
        self.assertEqual(Organization.objects.count(), 0)

    def test_create_provisions_owner_and_default_workspace_atomically(self) -> None:
        client = _csrf_client()
        _login(client, self.owner.email, self.password)
        response = client.post(
            "/api/v1/organizations",
            {
                "name": "Acme Tools",
                "slug": "Acme-Tools",
                "timezone": "Asia/Kolkata",
                "id": "00000000-0000-4000-8000-000000000099",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        payload = response.json()["organization"]
        self.assertEqual(payload["slug"], "acme-tools")
        self.assertEqual(payload["name"], "Acme Tools")
        self.assertEqual(payload["timezone"], "Asia/Kolkata")
        self.assertNotEqual(payload["id"], "00000000-0000-4000-8000-000000000099")

        bind_tenant(payload["id"])
        organization = Organization.objects.get(pk=payload["id"])
        workspace = Workspace.objects.get(organization=organization)
        membership = Membership.objects.get(organization=organization, user=self.owner)
        self.assertTrue(workspace.is_default)
        self.assertEqual(workspace.name, "Default")
        self.assertEqual(membership.role, Membership.Role.OWNER)
        self.assertEqual(membership.status, Membership.Status.ACTIVE)

        listed = client.get("/api/v1/organizations")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(
            [item["id"] for item in listed.json()["organizations"]],
            [str(organization.id)],
        )

    def test_duplicate_slug_returns_conflict_and_creates_nothing(self) -> None:
        client = _csrf_client()
        _login(client, self.owner.email, self.password)
        first = client.post(
            "/api/v1/organizations",
            {"name": "Acme Tools", "slug": "acme-tools"},
            format="json",
        )
        self.assertEqual(first.status_code, 201)
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        conflict = client.post(
            "/api/v1/organizations",
            {"name": "Other Acme", "slug": "acme-tools"},
            format="json",
        )
        self.assertEqual(conflict.status_code, 409)
        self.assertEqual(conflict.json()["error"]["code"], "UNIQUE_CONFLICT")
        bind_tenant(first.json()["organization"]["id"])
        self.assertEqual(Organization.objects.filter(slug="acme-tools").count(), 1)
        self.assertEqual(Workspace.objects.count(), 1)
        self.assertEqual(Membership.objects.count(), 1)

    def test_list_hides_organizations_the_actor_does_not_belong_to(self) -> None:
        owner_client = _csrf_client()
        _login(owner_client, self.owner.email, self.password)
        created = owner_client.post(
            "/api/v1/organizations",
            {"name": "Acme Tools", "slug": "acme-tools"},
            format="json",
        )
        self.assertEqual(created.status_code, 201)

        other_client = _csrf_client()
        _login(other_client, self.other.email, self.password)
        listed = other_client.get("/api/v1/organizations")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(listed.json()["organizations"], [])

    def test_invalid_slug_and_timezone_are_rejected(self) -> None:
        client = _csrf_client()
        _login(client, self.owner.email, self.password)
        bad_slug = client.post(
            "/api/v1/organizations",
            {"name": "Acme Tools", "slug": "acme_tools"},
            format="json",
        )
        bad_tz = client.post(
            "/api/v1/organizations",
            {"name": "Acme Tools", "slug": "acme-tools", "timezone": "Not/AZone"},
            format="json",
        )
        self.assertEqual(bad_slug.status_code, 400)
        self.assertEqual(bad_tz.status_code, 400)
        bind_user(self.owner.id)
        self.assertEqual(Organization.objects.count(), 0)


class ConcurrentOrganizationCreateTests(TransactionTestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("race-owner@example.com", self.password)

    def test_concurrent_duplicate_slug_allows_one_organization(self) -> None:
        def _create() -> int:
            try:
                client = _csrf_client()
                _login(client, self.owner.email, self.password)
                response = client.post(
                    "/api/v1/organizations",
                    {"name": "Race Org", "slug": "race-org"},
                    format="json",
                )
                return response.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: _create(), range(2)))

        self.assertEqual(sorted(results), [201, 409])
        with owner_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    "SELECT count(*) FROM tenancy_organization WHERE slug = %s",
                    ["race-org"],
                )
                self.assertEqual(cursor.fetchone()[0], 1)
                cursor.execute("SELECT count(*) FROM tenancy_workspace")
                self.assertEqual(cursor.fetchone()[0], 1)
                cursor.execute("SELECT count(*) FROM tenancy_membership")
                self.assertEqual(cursor.fetchone()[0], 1)

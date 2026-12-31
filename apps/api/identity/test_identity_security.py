from django.contrib.auth.hashers import get_hasher
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from identity.models import User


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


class IdentitySecurityTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        mail.outbox.clear()
        self.password = "synthetic-pass-1"
        self.user = _activate_user("secure@example.com", self.password)

    def test_password_is_hashed_and_not_stored_in_plaintext(self) -> None:
        self.user.refresh_from_db()
        self.assertNotEqual(self.user.password, self.password)
        self.assertTrue(self.user.password.startswith("md5$") or "$" in self.user.password)
        self.assertTrue(self.user.check_password(self.password))
        self.assertFalse(get_hasher("default").algorithm == "")

    def test_logout_all_without_csrf_is_rejected(self) -> None:
        session_client = _csrf_client()
        login = session_client.post(
            "/api/v1/auth/login",
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        bare = APIClient(enforce_csrf_checks=True)
        bare.cookies = session_client.cookies
        response = bare.post("/api/v1/auth/logout-all", format="json")
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "FORBIDDEN")
        self.assertEqual(session_client.get("/api/v1/auth/me").status_code, 200)

    def test_anonymous_logout_all_requires_authentication(self) -> None:
        client = _csrf_client()
        response = client.post("/api/v1/auth/logout-all", format="json")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "AUTH_REQUIRED")

    @override_settings(IDENTITY_RESET_IP_LIMIT=1)
    def test_reset_attempts_are_throttled(self) -> None:
        client = APIClient()
        first = client.post(
            "/api/v1/auth/password/reset",
            {"token": "invalid-token", "password": "synthetic-pass-2"},
            format="json",
        )
        second = client.post(
            "/api/v1/auth/password/reset",
            {"token": "invalid-token", "password": "synthetic-pass-2"},
            format="json",
        )
        self.assertEqual(first.status_code, 400)
        self.assertEqual(second.status_code, 429)
        self.assertEqual(second.json()["error"]["code"], "RATE_LIMITED")

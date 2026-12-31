from io import StringIO

from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from identity.models import MfaRecoveryCode, User
from identity.totp import totp_code


def _csrf_client() -> APIClient:
    client = APIClient(enforce_csrf_checks=True)
    response = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=response.json()["csrfToken"])
    return client


class MfaOperatorResetTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.user = User.objects.create_user("lost-mfa@example.com", self.password)
        self.user.email_verified_at = timezone.now()
        self.user.state = User.State.ACTIVE
        self.user.is_staff = True
        self.user.save()

    def _enroll(self, client: APIClient) -> None:
        login = client.post(
            "/api/v1/auth/login",
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        secret = client.post("/api/v1/auth/mfa/enroll", format="json").json()["secret"]
        confirmed = client.post(
            "/api/v1/auth/mfa/confirm",
            {"code": totp_code(secret)},
            format="json",
        )
        self.assertEqual(confirmed.status_code, 200)

    def test_operator_disable_revokes_sessions_and_requires_reenrollment(self) -> None:
        client = _csrf_client()
        self._enroll(client)
        self.assertEqual(client.get("/api/v1/auth/me").status_code, 200)
        self.assertEqual(MfaRecoveryCode.objects.filter(user=self.user).count(), 8)

        output = StringIO()
        call_command(
            "disable_mfa",
            email=self.user.email,
            confirm_email=self.user.email,
            stdout=output,
        )
        self.assertIn("Disabled MFA", output.getvalue())
        self.assertNotIn("secret", output.getvalue().lower())

        self.user.refresh_from_db()
        self.assertFalse(self.user.mfa_enabled)
        self.assertEqual(self.user.mfa_secret, "")
        self.assertEqual(MfaRecoveryCode.objects.filter(user=self.user).count(), 0)
        self.assertEqual(client.get("/api/v1/auth/me").status_code, 401)

        again = _csrf_client()
        login = again.post(
            "/api/v1/auth/login",
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        self.assertEqual(login.json()["status"], "authenticated")
        self.assertTrue(login.json()["user"]["mfaEnrollmentRequired"])

    def test_operator_disable_requires_matching_email_confirmation(self) -> None:
        client = _csrf_client()
        self._enroll(client)
        with self.assertRaises(CommandError):
            call_command(
                "disable_mfa",
                email=self.user.email,
                confirm_email="other@example.com",
            )
        self.user.refresh_from_db()
        self.assertTrue(self.user.mfa_enabled)
        self.assertEqual(client.get("/api/v1/auth/me").status_code, 200)

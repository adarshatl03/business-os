from datetime import timedelta

from django.contrib.sessions.models import Session
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from identity.models import PasswordResetToken, User
from identity.tokens import digest_token


def _csrf_client() -> APIClient:
    client = APIClient(enforce_csrf_checks=True)
    response = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=response.json()["csrfToken"])
    return client


def _token_from_outbox() -> str:
    body = mail.outbox[-1].body
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    return lines[1]


def _activate_user(email: str, password: str) -> User:
    user = User.objects.create_user(email, password)
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


@override_settings(
    IDENTITY_FORGOT_EMAIL_LIMIT=2,
    IDENTITY_FORGOT_IP_LIMIT=10,
)
class PasswordResetApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        mail.outbox.clear()
        self.password = "synthetic-pass-1"
        self.new_password = "synthetic-pass-2"
        self.user = _activate_user("reset@example.com", self.password)

    def test_forgot_sends_digest_token_for_active_user(self) -> None:
        client = APIClient()
        response = client.post(
            "/api/v1/auth/password/forgot",
            {"email": "Reset@Example.com"},
            format="json",
            HTTP_X_REQUEST_ID="req-forgot-01",
        )
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json()["status"], "accepted")
        self.assertEqual(response.json()["requestId"], "req-forgot-01")
        self.assertEqual(len(mail.outbox), 1)
        raw_token = _token_from_outbox()
        stored = PasswordResetToken.objects.get(user=self.user)
        self.assertEqual(stored.token_digest, digest_token(raw_token))
        self.assertNotEqual(stored.token_digest, raw_token)

    def test_forgot_unknown_pending_and_deactivated_match_safe_response(self) -> None:
        pending = User.objects.create_user("pending-reset@example.com", self.password)
        deactivated = _activate_user("gone@example.com", self.password)
        deactivated.state = User.State.DEACTIVATED
        deactivated.save()
        client = APIClient()
        unknown = client.post(
            "/api/v1/auth/password/forgot",
            {"email": "missing@example.com"},
            format="json",
        )
        pending_response = client.post(
            "/api/v1/auth/password/forgot",
            {"email": pending.email},
            format="json",
        )
        deactivated_response = client.post(
            "/api/v1/auth/password/forgot",
            {"email": deactivated.email},
            format="json",
        )
        known = client.post(
            "/api/v1/auth/password/forgot",
            {"email": self.user.email},
            format="json",
        )
        for response in (unknown, pending_response, deactivated_response, known):
            self.assertEqual(response.status_code, 202)
            self.assertEqual(response.json()["message"], known.json()["message"])
        self.assertEqual(len(mail.outbox), 1)
        self.assertFalse(PasswordResetToken.objects.filter(user=pending).exists())
        self.assertFalse(PasswordResetToken.objects.filter(user=deactivated).exists())

    def test_reset_updates_password_and_revokes_sessions(self) -> None:
        session_client = _csrf_client()
        login = session_client.post(
            "/api/v1/auth/login",
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        me = session_client.get("/api/v1/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertTrue(Session.objects.exists())

        forgot = APIClient().post(
            "/api/v1/auth/password/forgot",
            {"email": self.user.email},
            format="json",
        )
        self.assertEqual(forgot.status_code, 202)
        raw_token = _token_from_outbox()
        reset = APIClient().post(
            "/api/v1/auth/password/reset",
            {"token": raw_token, "password": self.new_password},
            format="json",
            HTTP_X_REQUEST_ID="req-reset-01",
        )
        self.assertEqual(reset.status_code, 200)
        self.assertEqual(reset.json()["status"], "reset")
        self.assertEqual(reset.json()["requestId"], "req-reset-01")

        revoked = session_client.get("/api/v1/auth/me")
        self.assertEqual(revoked.status_code, 401)

        login_old = _csrf_client().post(
            "/api/v1/auth/login",
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        login_new = _csrf_client().post(
            "/api/v1/auth/login",
            {"email": self.user.email, "password": self.new_password},
            format="json",
        )
        self.assertEqual(login_old.status_code, 401)
        self.assertEqual(login_new.status_code, 200)

    def test_replayed_reset_token_fails(self) -> None:
        APIClient().post(
            "/api/v1/auth/password/forgot",
            {"email": self.user.email},
            format="json",
        )
        raw_token = _token_from_outbox()
        first = APIClient().post(
            "/api/v1/auth/password/reset",
            {"token": raw_token, "password": self.new_password},
            format="json",
        )
        second = APIClient().post(
            "/api/v1/auth/password/reset",
            {"token": raw_token, "password": "synthetic-pass-3"},
            format="json",
        )
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 400)
        self.assertEqual(second.json()["error"]["code"], "VALIDATION_FAILED")
        self.assertEqual(
            second.json()["error"]["fields"][0]["message"],
            "The reset token is invalid or expired.",
        )

    def test_expired_reset_token_fails(self) -> None:
        APIClient().post(
            "/api/v1/auth/password/forgot",
            {"email": self.user.email},
            format="json",
        )
        raw_token = _token_from_outbox()
        token = PasswordResetToken.objects.get()
        PasswordResetToken.objects.filter(pk=token.pk).update(
            created_at=timezone.now() - timedelta(hours=3),
            expires_at=timezone.now() - timedelta(hours=1),
        )
        response = APIClient().post(
            "/api/v1/auth/password/reset",
            {"token": raw_token, "password": self.new_password},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        login = _csrf_client().post(
            "/api/v1/auth/login",
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        self.assertEqual(login.status_code, 200)

    def test_forgot_is_throttled(self) -> None:
        payload = {"email": self.user.email}
        client = APIClient()
        first = client.post("/api/v1/auth/password/forgot", payload, format="json")
        second = client.post("/api/v1/auth/password/forgot", payload, format="json")
        third = client.post("/api/v1/auth/password/forgot", payload, format="json")
        self.assertEqual(first.status_code, 202)
        self.assertEqual(second.status_code, 202)
        self.assertEqual(third.status_code, 429)
        self.assertEqual(third.json()["error"]["code"], "RATE_LIMITED")

    def test_reset_without_csrf_is_rejected(self) -> None:
        client = APIClient(enforce_csrf_checks=True)
        response = client.post(
            "/api/v1/auth/password/reset",
            {"token": "not-a-token", "password": self.new_password},
            format="json",
            HTTP_X_REQUEST_ID="req-reset-csrf",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "FORBIDDEN")
        self.assertEqual(response.json()["error"]["message"], "CSRF verification failed.")

    def test_weak_password_does_not_consume_token(self) -> None:
        APIClient().post(
            "/api/v1/auth/password/forgot",
            {"email": self.user.email},
            format="json",
        )
        raw_token = _token_from_outbox()
        weak = APIClient().post(
            "/api/v1/auth/password/reset",
            {"token": raw_token, "password": "short"},
            format="json",
        )
        self.assertEqual(weak.status_code, 400)
        self.assertEqual(weak.json()["error"]["fields"][0]["fieldId"], "password")
        retry = APIClient().post(
            "/api/v1/auth/password/reset",
            {"token": raw_token, "password": self.new_password},
            format="json",
        )
        self.assertEqual(retry.status_code, 200)

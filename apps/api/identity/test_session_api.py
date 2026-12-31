from datetime import timedelta

from django.contrib.sessions.models import Session
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from identity.models import User


def _csrf_client() -> APIClient:
    client = APIClient(enforce_csrf_checks=True)
    response = client.get("/api/v1/auth/csrf", HTTP_X_REQUEST_ID="req-csrf-01")
    client.credentials(HTTP_X_CSRFTOKEN=response.json()["csrfToken"])
    return client


def _activate_user(email: str, password: str) -> User:
    user = User.objects.create_user(email, password)
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class SessionApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        mail.outbox.clear()
        self.password = "synthetic-pass-1"
        self.user = _activate_user("session@example.com", self.password)

    def test_login_sets_httponly_session_and_rotates_key(self) -> None:
        client = _csrf_client()
        session = client.session
        session["pre_login"] = "1"
        session.save()
        previous_key = session.session_key

        response = client.post(
            "/api/v1/auth/login",
            {"email": "Session@Example.com", "password": self.password},
            format="json",
            HTTP_X_REQUEST_ID="req-login-01",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "authenticated")
        self.assertEqual(response.json()["user"]["email"], "session@example.com")
        self.assertEqual(response.json()["requestId"], "req-login-01")
        self.assertNotEqual(client.session.session_key, previous_key)
        cookie = response.cookies["sessionid"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")

        me = client.get("/api/v1/auth/me", HTTP_X_REQUEST_ID="req-me-01")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["user"]["id"], str(self.user.id))

    def test_login_rejects_invalid_pending_and_unknown_with_same_error(self) -> None:
        pending = User.objects.create_user("pending@example.com", self.password)
        client = _csrf_client()
        unknown = client.post(
            "/api/v1/auth/login",
            {"email": "missing@example.com", "password": self.password},
            format="json",
        )
        wrong = client.post(
            "/api/v1/auth/login",
            {"email": "session@example.com", "password": "wrong-password"},
            format="json",
        )
        pending_login = client.post(
            "/api/v1/auth/login",
            {"email": pending.email, "password": self.password},
            format="json",
        )
        for response in (unknown, wrong, pending_login):
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json()["error"]["code"], "AUTH_REQUIRED")
            self.assertEqual(response.json()["error"]["message"], "Invalid email or password.")

    def test_csrf_cookie_is_httponly(self) -> None:
        client = APIClient(enforce_csrf_checks=True)
        response = client.get("/api/v1/auth/csrf")
        self.assertEqual(response.status_code, 200)
        cookie = response.cookies["csrftoken"]
        self.assertTrue(cookie["httponly"])
        self.assertEqual(cookie["samesite"], "Lax")
        self.assertTrue(response.json()["csrfToken"])

    def test_login_without_csrf_is_rejected(self) -> None:
        client = APIClient(enforce_csrf_checks=True)
        response = client.post(
            "/api/v1/auth/login",
            {"email": "session@example.com", "password": self.password},
            format="json",
            HTTP_X_REQUEST_ID="req-csrf-missing",
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json()["error"]["code"], "FORBIDDEN")
        self.assertEqual(response.json()["error"]["message"], "CSRF verification failed.")

    def test_logout_revokes_current_session(self) -> None:
        client = _csrf_client()
        login = client.post(
            "/api/v1/auth/login",
            {"email": "session@example.com", "password": self.password},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        logout = client.post("/api/v1/auth/logout", format="json")
        self.assertEqual(logout.status_code, 204)
        me = client.get("/api/v1/auth/me")
        self.assertEqual(me.status_code, 401)
        self.assertEqual(me.json()["error"]["code"], "AUTH_REQUIRED")

    def test_me_requires_session(self) -> None:
        client = APIClient()
        response = client.get("/api/v1/auth/me", HTTP_X_REQUEST_ID="req-me-anon")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["requestId"], "req-me-anon")

    def test_expired_session_cannot_read_me(self) -> None:
        client = _csrf_client()
        login = client.post(
            "/api/v1/auth/login",
            {"email": "session@example.com", "password": self.password},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        Session.objects.all().update(expire_date=timezone.now() - timedelta(seconds=1))
        me = client.get("/api/v1/auth/me")
        self.assertEqual(me.status_code, 401)
        self.assertEqual(me.json()["error"]["code"], "AUTH_REQUIRED")

    def test_deactivated_user_session_is_rejected(self) -> None:
        client = _csrf_client()
        login = client.post(
            "/api/v1/auth/login",
            {"email": "session@example.com", "password": self.password},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        self.user.state = User.State.DEACTIVATED
        self.user.save()
        me = client.get("/api/v1/auth/me")
        self.assertEqual(me.status_code, 401)
        self.assertEqual(me.json()["error"]["code"], "AUTH_REQUIRED")
        deactivated_login = _csrf_client().post(
            "/api/v1/auth/login",
            {"email": "session@example.com", "password": self.password},
            format="json",
        )
        self.assertEqual(deactivated_login.status_code, 401)
        self.assertEqual(deactivated_login.json()["error"]["message"], "Invalid email or password.")

    def test_logout_all_revokes_other_device_sessions(self) -> None:
        first = _csrf_client()
        second = _csrf_client()
        self.assertEqual(
            first.post(
                "/api/v1/auth/login",
                {"email": "session@example.com", "password": self.password},
                format="json",
            ).status_code,
            200,
        )
        self.assertEqual(
            second.post(
                "/api/v1/auth/login",
                {"email": "session@example.com", "password": self.password},
                format="json",
            ).status_code,
            200,
        )
        csrf = first.get("/api/v1/auth/csrf")
        first.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        logout_all = first.post("/api/v1/auth/logout-all", format="json")
        self.assertEqual(logout_all.status_code, 204)
        self.assertEqual(first.get("/api/v1/auth/me").status_code, 401)
        self.assertEqual(second.get("/api/v1/auth/me").status_code, 401)

    @override_settings(IDENTITY_LOGIN_EMAIL_LIMIT=2, IDENTITY_LOGIN_IP_LIMIT=20)
    def test_failed_logins_lock_the_account_until_window_expires(self) -> None:
        client = _csrf_client()
        first = client.post(
            "/api/v1/auth/login",
            {"email": "session@example.com", "password": "wrong-password"},
            format="json",
        )
        second = client.post(
            "/api/v1/auth/login",
            {"email": "session@example.com", "password": "wrong-password"},
            format="json",
        )
        locked = client.post(
            "/api/v1/auth/login",
            {"email": "session@example.com", "password": self.password},
            format="json",
        )
        self.assertEqual(first.status_code, 401)
        self.assertEqual(second.status_code, 401)
        self.assertEqual(first.json()["error"]["message"], "Invalid email or password.")
        self.assertEqual(locked.status_code, 429)
        self.assertEqual(locked.json()["error"]["code"], "RATE_LIMITED")

    @override_settings(IDENTITY_LOGIN_EMAIL_LIMIT=2, IDENTITY_LOGIN_IP_LIMIT=20)
    def test_successful_login_clears_failure_count(self) -> None:
        client = _csrf_client()
        failed = client.post(
            "/api/v1/auth/login",
            {"email": "session@example.com", "password": "wrong-password"},
            format="json",
        )
        success = client.post(
            "/api/v1/auth/login",
            {"email": "session@example.com", "password": self.password},
            format="json",
        )
        self.assertEqual(failed.status_code, 401)
        self.assertEqual(success.status_code, 200)
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        again = client.post(
            "/api/v1/auth/login",
            {"email": "session@example.com", "password": "wrong-password"},
            format="json",
        )
        self.assertEqual(again.status_code, 401)

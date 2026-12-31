from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from identity.mfa_crypto import decrypt_mfa_secret
from identity.models import MfaRecoveryCode, User
from identity.totp import totp_code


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


class MfaApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.user = _activate_user("staff@example.com", self.password, staff=True)

    def test_privileged_user_can_enroll_and_must_complete_mfa_on_login(self) -> None:
        client = _csrf_client()
        login = client.post(
            "/api/v1/auth/login",
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        self.assertTrue(login.json()["user"]["mfaEnrollmentRequired"])

        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        enroll = client.post("/api/v1/auth/mfa/enroll", format="json")
        self.assertEqual(enroll.status_code, 200)
        secret = enroll.json()["secret"]
        confirm = client.post(
            "/api/v1/auth/mfa/confirm",
            {"code": totp_code(secret)},
            format="json",
        )
        self.assertEqual(confirm.status_code, 200)
        self.assertEqual(confirm.json()["status"], "mfa_enabled")
        self.assertEqual(len(confirm.json()["recoveryCodes"]), 8)
        self.assertEqual(MfaRecoveryCode.objects.filter(user=self.user).count(), 8)

        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        replay_confirm = client.post(
            "/api/v1/auth/mfa/confirm",
            {"code": totp_code(secret)},
            format="json",
        )
        self.assertEqual(replay_confirm.status_code, 400)
        self.assertEqual(replay_confirm.json()["error"]["code"], "MFA_ALREADY_ENABLED")
        self.assertEqual(replay_confirm.json()["error"]["message"], "MFA is already enabled.")
        self.assertEqual(MfaRecoveryCode.objects.filter(user=self.user).count(), 8)

        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        client.post("/api/v1/auth/logout", format="json")

        challenged = _csrf_client()
        pending = challenged.post(
            "/api/v1/auth/login",
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        self.assertEqual(pending.status_code, 200)
        self.assertEqual(pending.json()["status"], "mfa_required")
        self.assertEqual(challenged.get("/api/v1/auth/me").status_code, 401)

        bad = challenged.post(
            "/api/v1/auth/mfa/verify",
            {"challenge": pending.json()["challenge"], "code": "000000"},
            format="json",
        )
        self.assertEqual(bad.status_code, 400)

        verified = challenged.post(
            "/api/v1/auth/mfa/verify",
            {"challenge": pending.json()["challenge"], "code": totp_code(secret)},
            format="json",
        )
        self.assertEqual(verified.status_code, 200)
        self.assertEqual(verified.json()["status"], "authenticated")
        self.assertEqual(challenged.get("/api/v1/auth/me").status_code, 200)

        csrf = challenged.get("/api/v1/auth/csrf")
        challenged.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        replay = challenged.post(
            "/api/v1/auth/mfa/verify",
            {"challenge": pending.json()["challenge"], "code": totp_code(secret)},
            format="json",
        )
        self.assertEqual(replay.status_code, 400)

    def test_unenrolled_privileged_session_cannot_use_organization_apis(self) -> None:
        client = _csrf_client()
        login = client.post(
            "/api/v1/auth/login",
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        self.assertTrue(login.json()["user"]["mfaEnrollmentRequired"])
        self.assertEqual(client.get("/api/v1/auth/me").status_code, 200)
        blocked = client.get("/api/v1/organizations")
        self.assertEqual(blocked.status_code, 403)
        self.assertEqual(blocked.json()["error"]["code"], "MFA_ENROLLMENT_REQUIRED")
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        secret = client.post("/api/v1/auth/mfa/enroll", format="json").json()["secret"]
        confirmed = client.post(
            "/api/v1/auth/mfa/confirm",
            {"code": totp_code(secret)},
            format="json",
        )
        self.assertEqual(confirmed.status_code, 200)
        allowed = client.get("/api/v1/organizations")
        self.assertEqual(allowed.status_code, 200)

    def test_recovery_code_completes_mfa_once(self) -> None:
        client = _csrf_client()
        client.post(
            "/api/v1/auth/login",
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        secret = client.post("/api/v1/auth/mfa/enroll", format="json").json()["secret"]
        recovery = client.post(
            "/api/v1/auth/mfa/confirm",
            {"code": totp_code(secret)},
            format="json",
        ).json()["recoveryCodes"][0]
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        client.post("/api/v1/auth/logout", format="json")

        challenged = _csrf_client()
        pending = challenged.post(
            "/api/v1/auth/login",
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        first = challenged.post(
            "/api/v1/auth/mfa/verify",
            {"challenge": pending.json()["challenge"], "code": recovery},
            format="json",
        )
        self.assertEqual(first.status_code, 200)
        csrf = challenged.get("/api/v1/auth/csrf")
        challenged.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        challenged.post("/api/v1/auth/logout", format="json")

        again = _csrf_client()
        pending_again = again.post(
            "/api/v1/auth/login",
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        reused = again.post(
            "/api/v1/auth/mfa/verify",
            {"challenge": pending_again.json()["challenge"], "code": recovery},
            format="json",
        )
        self.assertEqual(reused.status_code, 400)

    def test_enroll_cannot_disable_already_enabled_mfa(self) -> None:
        client = _csrf_client()
        client.post(
            "/api/v1/auth/login",
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        secret = client.post("/api/v1/auth/mfa/enroll", format="json").json()["secret"]
        confirmed = client.post(
            "/api/v1/auth/mfa/confirm",
            {"code": totp_code(secret)},
            format="json",
        )
        self.assertEqual(confirmed.status_code, 200)

        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        blocked = client.post("/api/v1/auth/mfa/enroll", format="json")
        self.assertEqual(blocked.status_code, 400)
        self.assertEqual(blocked.json()["error"]["code"], "MFA_ALREADY_ENABLED")
        self.assertEqual(blocked.json()["error"]["message"], "MFA is already enabled.")
        self.user.refresh_from_db()
        self.assertTrue(self.user.mfa_enabled)
        self.assertNotEqual(self.user.mfa_secret, secret)
        self.assertEqual(decrypt_mfa_secret(self.user.mfa_secret), secret)
        self.assertEqual(client.get("/api/v1/auth/me").status_code, 200)

        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        client.post("/api/v1/auth/logout", format="json")
        challenged = _csrf_client()
        pending = challenged.post(
            "/api/v1/auth/login",
            {"email": self.user.email, "password": self.password},
            format="json",
        )
        self.assertEqual(pending.json()["status"], "mfa_required")
        self.assertEqual(challenged.get("/api/v1/auth/me").status_code, 401)

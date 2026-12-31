from datetime import timedelta

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from identity.models import EmailVerificationToken, User
from identity.tokens import digest_token


def _token_from_outbox() -> str:
    body = mail.outbox[-1].body
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    return lines[1]


@override_settings(
    IDENTITY_RESEND_EMAIL_LIMIT=2,
    IDENTITY_RESEND_IP_LIMIT=10,
    IDENTITY_REGISTER_EMAIL_LIMIT=10,
    IDENTITY_REGISTER_IP_LIMIT=20,
)
class AuthApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        mail.outbox.clear()
        self.client = APIClient()

    def test_register_creates_pending_user_and_sends_digest_token(self) -> None:
        response = self.client.post(
            "/api/v1/auth/register",
            {"email": "  Founder@Example.COM ", "password": "synthetic-pass-1"},
            format="json",
            HTTP_X_REQUEST_ID="req-register-01",
        )
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json()["status"], "accepted")
        self.assertEqual(response.json()["requestId"], "req-register-01")
        user = User.objects.get(email="founder@example.com")
        self.assertEqual(user.state, User.State.PENDING_VERIFICATION)
        self.assertFalse(user.is_active)
        self.assertEqual(len(mail.outbox), 1)
        raw_token = _token_from_outbox()
        stored = EmailVerificationToken.objects.get(user=user)
        self.assertEqual(stored.token_digest, digest_token(raw_token))
        self.assertNotEqual(stored.token_digest, raw_token)
        self.assertIsNone(stored.used_at)

    def test_duplicate_register_returns_same_safe_response(self) -> None:
        payload = {"email": "owner@example.com", "password": "synthetic-pass-1"}
        first = self.client.post("/api/v1/auth/register", payload, format="json")
        second = self.client.post(
            "/api/v1/auth/register",
            {"email": "OWNER@example.com", "password": "synthetic-pass-2"},
            format="json",
        )
        self.assertEqual(first.status_code, 202)
        self.assertEqual(second.status_code, 202)
        self.assertEqual(first.json()["message"], second.json()["message"])
        self.assertEqual(User.objects.filter(email="owner@example.com").count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_verify_email_activates_account(self) -> None:
        self.client.post(
            "/api/v1/auth/register",
            {"email": "verify@example.com", "password": "synthetic-pass-1"},
            format="json",
        )
        raw_token = _token_from_outbox()
        response = self.client.post(
            "/api/v1/auth/verify-email",
            {"token": raw_token},
            format="json",
            HTTP_X_REQUEST_ID="req-verify-01",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "verified")
        user = User.objects.get(email="verify@example.com")
        self.assertEqual(user.state, User.State.ACTIVE)
        self.assertTrue(user.is_active)
        self.assertIsNotNone(user.email_verified_at)

    def test_replayed_verification_token_fails(self) -> None:
        self.client.post(
            "/api/v1/auth/register",
            {"email": "replay@example.com", "password": "synthetic-pass-1"},
            format="json",
        )
        raw_token = _token_from_outbox()
        first = self.client.post("/api/v1/auth/verify-email", {"token": raw_token}, format="json")
        second = self.client.post("/api/v1/auth/verify-email", {"token": raw_token}, format="json")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 400)
        self.assertEqual(second.json()["error"]["code"], "VALIDATION_FAILED")
        self.assertEqual(second.json()["error"]["fields"][0]["fieldId"], "token")
        self.assertEqual(
            second.json()["error"]["fields"][0]["message"],
            "The verification token is invalid or expired.",
        )

    def test_expired_verification_token_fails(self) -> None:
        self.client.post(
            "/api/v1/auth/register",
            {"email": "expired@example.com", "password": "synthetic-pass-1"},
            format="json",
        )
        raw_token = _token_from_outbox()
        token = EmailVerificationToken.objects.get()
        EmailVerificationToken.objects.filter(pk=token.pk).update(
            created_at=timezone.now() - timedelta(hours=2),
            expires_at=timezone.now() - timedelta(hours=1),
        )
        response = self.client.post(
            "/api/v1/auth/verify-email", {"token": raw_token}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        user = User.objects.get(email="expired@example.com")
        self.assertEqual(user.state, User.State.PENDING_VERIFICATION)

    def test_resend_issues_new_token_and_invalidates_previous(self) -> None:
        self.client.post(
            "/api/v1/auth/register",
            {"email": "resend@example.com", "password": "synthetic-pass-1"},
            format="json",
        )
        first_token = _token_from_outbox()
        response = self.client.post(
            "/api/v1/auth/resend-verification",
            {"email": "Resend@Example.com"},
            format="json",
        )
        self.assertEqual(response.status_code, 202)
        second_token = _token_from_outbox()
        self.assertNotEqual(first_token, second_token)
        stale = self.client.post("/api/v1/auth/verify-email", {"token": first_token}, format="json")
        fresh = self.client.post(
            "/api/v1/auth/verify-email", {"token": second_token}, format="json"
        )
        self.assertEqual(stale.status_code, 400)
        self.assertEqual(fresh.status_code, 200)

    def test_resend_unknown_email_matches_pending_response(self) -> None:
        pending = self.client.post(
            "/api/v1/auth/resend-verification",
            {"email": "missing@example.com"},
            format="json",
        )
        self.client.post(
            "/api/v1/auth/register",
            {"email": "known@example.com", "password": "synthetic-pass-1"},
            format="json",
        )
        known = self.client.post(
            "/api/v1/auth/resend-verification",
            {"email": "known@example.com"},
            format="json",
        )
        self.assertEqual(pending.status_code, 202)
        self.assertEqual(known.status_code, 202)
        self.assertEqual(pending.json()["message"], known.json()["message"])
        self.assertEqual(len(mail.outbox), 2)

    def test_resend_is_throttled(self) -> None:
        payload = {"email": "throttle@example.com"}
        first = self.client.post("/api/v1/auth/resend-verification", payload, format="json")
        second = self.client.post("/api/v1/auth/resend-verification", payload, format="json")
        third = self.client.post("/api/v1/auth/resend-verification", payload, format="json")
        self.assertEqual(first.status_code, 202)
        self.assertEqual(second.status_code, 202)
        self.assertEqual(third.status_code, 429)
        self.assertEqual(third.json()["error"]["code"], "RATE_LIMITED")
        self.assertTrue(third["Retry-After"])

    def test_malformed_register_payload_is_rejected(self) -> None:
        response = self.client.post(
            "/api/v1/auth/register",
            {"email": "not-an-email", "password": "short"},
            format="json",
            HTTP_X_REQUEST_ID="req-invalid-01",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "VALIDATION_FAILED")
        self.assertEqual(response.json()["error"]["requestId"], "req-invalid-01")
        field_ids = {item["fieldId"] for item in response.json()["error"]["fields"]}
        self.assertEqual(field_ids, {"email"})
        self.assertEqual(User.objects.count(), 0)
        self.assertEqual(len(mail.outbox), 0)

    def test_weak_register_password_uses_password_field_id(self) -> None:
        response = self.client.post(
            "/api/v1/auth/register",
            {"email": "weak@example.com", "password": "short"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "VALIDATION_FAILED")
        self.assertEqual(response.json()["error"]["fields"][0]["fieldId"], "password")
        self.assertEqual(User.objects.count(), 0)

    def test_missing_register_fields_use_required_code(self) -> None:
        response = self.client.post("/api/v1/auth/register", {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["error"]["code"], "VALIDATION_FAILED")
        codes = {item["code"] for item in response.json()["error"]["fields"]}
        field_ids = {item["fieldId"] for item in response.json()["error"]["fields"]}
        self.assertEqual(codes, {"REQUIRED"})
        self.assertEqual(field_ids, {"email", "password"})

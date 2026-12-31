from pathlib import Path

from django.db import connection
from django.test import SimpleTestCase, TestCase, override_settings
from drf_spectacular.generators import SchemaGenerator
from jsonschema import Draft202012Validator
from rest_framework.test import APIClient

CONTRACT_PATH = Path(__file__).resolve().parents[3] / "contracts" / "openapi.v1.json"


def _validator_for(schema_name: str) -> Draft202012Validator:
    import json

    document = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "components": document["components"],
        **document["components"]["schemas"][schema_name],
    }
    return Draft202012Validator(schema)


@override_settings(ROOT_URLCONF="config.urls")
class HealthViewTests(SimpleTestCase):
    databases = {"default"}

    def setUp(self) -> None:
        self.client = APIClient()

    def test_health_returns_ok(self) -> None:
        response = self.client.get("/api/v1/health", HTTP_X_REQUEST_ID="req-test-01")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
        self.assertEqual(response.json()["service"], "businessos-api")
        self.assertEqual(response.json()["requestId"], "req-test-01")
        self.assertEqual(response["X-Request-Id"], "req-test-01")
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        self.assertEqual(response["X-Frame-Options"], "DENY")
        self.assertEqual(response["Referrer-Policy"], "same-origin")
        _validator_for("Health").validate(response.json())

    def test_request_log_includes_request_id_and_omits_secrets(self) -> None:
        with self.assertLogs("businessos.request", level="INFO") as captured:
            response = self.client.get(
                "/api/v1/health",
                HTTP_X_REQUEST_ID="req-test-01",
                HTTP_AUTHORIZATION="Bearer super-secret-token",
            )
        self.assertEqual(response.status_code, 200)
        log_output = "\n".join(captured.output)
        self.assertIn("req-test-01", log_output)
        self.assertNotIn("super-secret-token", log_output)
        self.assertNotIn("Authorization", log_output)

    def test_invalid_request_id_is_replaced(self) -> None:
        response = self.client.get("/api/v1/health", HTTP_X_REQUEST_ID="bad id")
        self.assertEqual(response.status_code, 200)
        generated = response["X-Request-Id"]
        self.assertNotEqual(generated, "bad id")
        self.assertEqual(response.json()["requestId"], generated)
        self.assertRegex(generated, r"^[A-Za-z0-9._-]{8,128}$")

    def test_method_not_allowed_uses_safe_error_shape(self) -> None:
        response = self.client.post("/api/v1/health", HTTP_X_REQUEST_ID="req-error-01")
        self.assertEqual(response.status_code, 405)
        self.assertEqual(response["X-Request-Id"], "req-error-01")
        self.assertEqual(
            response.json(),
            {
                "error": {
                    "code": "METHOD_NOT_ALLOWED",
                    "message": 'Method "POST" not allowed.',
                    "requestId": "req-error-01",
                }
            },
        )

    def test_schema_endpoint_matches_committed_contract_paths(self) -> None:
        response = self.client.get("/api/v1/schema", HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(
            sorted(payload["paths"]),
            [
                "/api/v1/auth/csrf",
                "/api/v1/auth/login",
                "/api/v1/auth/logout",
                "/api/v1/auth/logout-all",
                "/api/v1/auth/me",
                "/api/v1/auth/mfa/confirm",
                "/api/v1/auth/mfa/enroll",
                "/api/v1/auth/mfa/verify",
                "/api/v1/auth/password/forgot",
                "/api/v1/auth/password/reset",
                "/api/v1/auth/register",
                "/api/v1/auth/resend-verification",
                "/api/v1/auth/verify-email",
                "/api/v1/health",
                "/api/v1/invitations/{invitation_id}/accept",
                "/api/v1/operator/organizations/{organization_id}/mark-deleted",
                "/api/v1/operator/organizations/{organization_id}/suspend",
                "/api/v1/operator/organizations/{organization_id}/unsuspend",
                "/api/v1/organizations",
                "/api/v1/organizations/current",
                "/api/v1/organizations/{organization_id}",
                "/api/v1/organizations/{organization_id}/close",
                "/api/v1/organizations/{organization_id}/deletion-requests",
                "/api/v1/organizations/{organization_id}/export",
                "/api/v1/organizations/{organization_id}/invitations",
                "/api/v1/organizations/{organization_id}/invitations/{invitation_id}/revoke",
                "/api/v1/organizations/{organization_id}/members",
                "/api/v1/organizations/{organization_id}/members/{membership_id}",
                "/api/v1/organizations/{organization_id}/reopen",
                "/api/v1/organizations/{organization_id}/switch",
                "/api/v1/organizations/{organization_id}/transfer-owner",
                "/api/v1/ready",
            ],
        )
        self.assertEqual(payload["info"]["title"], "BusinessOS API")


@override_settings(ROOT_URLCONF="config.urls")
class ReadyViewTests(TestCase):
    def setUp(self) -> None:
        self.client = APIClient()

    def test_ready_uses_postgresql(self) -> None:
        self.assertEqual(connection.vendor, "postgresql")

    def test_ready_checks_database(self) -> None:
        response = self.client.get("/api/v1/ready", HTTP_X_REQUEST_ID="req-ready-01")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ready")
        self.assertEqual(response.json()["database"], "ok")
        self.assertEqual(response.json()["requestId"], "req-ready-01")
        self.assertEqual(response["X-Request-Id"], "req-ready-01")
        _validator_for("Ready").validate(response.json())


class OpenApiContractTests(SimpleTestCase):
    def test_generated_schema_matches_committed_contract(self) -> None:
        import json

        generated = SchemaGenerator().get_schema(request=None, public=True)
        committed = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
        self.assertEqual(generated, committed)

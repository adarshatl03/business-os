import os
import subprocess
import sys
from pathlib import Path

from django.conf import settings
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
        self.assertEqual(
            response["Content-Security-Policy"],
            "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        )
        self.assertEqual(
            response["Permissions-Policy"],
            "camera=(), microphone=(), geolocation=()",
        )
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(response["Cross-Origin-Resource-Policy"], "same-origin")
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
                "/api/v1/operator/organizations/{organization_id}/support-grants",
                "/api/v1/operator/organizations/{organization_id}/support-view",
                "/api/v1/operator/organizations/{organization_id}/suspend",
                "/api/v1/operator/organizations/{organization_id}/unsuspend",
                "/api/v1/organizations",
                "/api/v1/organizations/current",
                "/api/v1/organizations/{organization_id}",
                "/api/v1/organizations/{organization_id}/applications",
                "/api/v1/organizations/{organization_id}/applications/{application_id}",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/archive",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/dependencies",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/fields",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/fields/reorder",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/fields/{field_id}",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/fields/{field_id}/dependencies",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/fields/{field_id}/options",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/fields/{field_id}/options/reorder",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/fields/{field_id}/options/{option_id}",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/form-selection",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/forms",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/forms/runtime",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/forms/{form_id}",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/forms/{form_id}/runtime",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/entities/{entity_id}/views",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/migrations/history",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/migrations/history/{run_id}",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/migrations/preview",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/migrations/recovery",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/migrations/{preview_id}/approve",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/migrations/{preview_id}/execute",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/navigation",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/navigation/reorder",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/navigation/{item_id}",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/preview",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/publish",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/republish",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/rollback",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/runtime",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/schema-changes",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/unpublish",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/validate",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/versions",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/views/{view_id}",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/views/{view_id}/preview",
                "/api/v1/organizations/{organization_id}/applications/{application_id}/views/{view_id}/runtime",
                "/api/v1/organizations/{organization_id}/audit-events",
                "/api/v1/organizations/{organization_id}/close",
                "/api/v1/organizations/{organization_id}/deletion-requests",
                "/api/v1/organizations/{organization_id}/entities/{entity_id}/form-selection",
                "/api/v1/organizations/{organization_id}/entities/{entity_id}/forms/runtime",
                "/api/v1/organizations/{organization_id}/entities/{entity_id}/forms/{form_id}/runtime",
                "/api/v1/organizations/{organization_id}/entities/{entity_id}/imports",
                "/api/v1/organizations/{organization_id}/entities/{entity_id}/lookups",
                "/api/v1/organizations/{organization_id}/entities/{entity_id}/records",
                "/api/v1/organizations/{organization_id}/entities/{entity_id}/records/bulk-delete",
                "/api/v1/organizations/{organization_id}/entities/{entity_id}/records/deleted",
                "/api/v1/organizations/{organization_id}/entities/{entity_id}/records/export",
                "/api/v1/organizations/{organization_id}/entities/{entity_id}/records/query",
                "/api/v1/organizations/{organization_id}/entities/{entity_id}/saved-filters",
                "/api/v1/organizations/{organization_id}/entities/{entity_id}/schema",
                "/api/v1/organizations/{organization_id}/export",
                "/api/v1/organizations/{organization_id}/exports/{export_id}",
                "/api/v1/organizations/{organization_id}/exports/{export_id}/download",
                "/api/v1/organizations/{organization_id}/files/uploads",
                "/api/v1/organizations/{organization_id}/files/{file_id}",
                "/api/v1/organizations/{organization_id}/files/{file_id}/download",
                "/api/v1/organizations/{organization_id}/files/{file_id}/finalize",
                "/api/v1/organizations/{organization_id}/import-jobs/{job_id}",
                "/api/v1/organizations/{organization_id}/import-jobs/{job_id}/cancel",
                "/api/v1/organizations/{organization_id}/imports/{import_id}",
                "/api/v1/organizations/{organization_id}/imports/{import_id}/commit",
                "/api/v1/organizations/{organization_id}/imports/{import_id}/errors",
                "/api/v1/organizations/{organization_id}/invitations",
                "/api/v1/organizations/{organization_id}/invitations/{invitation_id}/revoke",
                "/api/v1/organizations/{organization_id}/lookups/users",
                "/api/v1/organizations/{organization_id}/members",
                "/api/v1/organizations/{organization_id}/members/{membership_id}",
                "/api/v1/organizations/{organization_id}/members/{membership_id}/roles",
                "/api/v1/organizations/{organization_id}/members/{membership_id}/roles/{role_key}",
                "/api/v1/organizations/{organization_id}/records/{record_id}",
                "/api/v1/organizations/{organization_id}/records/{record_id}/attachments",
                "/api/v1/organizations/{organization_id}/records/{record_id}/attachments/{attachment_id}",
                "/api/v1/organizations/{organization_id}/records/{record_id}/history",
                "/api/v1/organizations/{organization_id}/records/{record_id}/restore",
                "/api/v1/organizations/{organization_id}/reopen",
                "/api/v1/organizations/{organization_id}/roles",
                "/api/v1/organizations/{organization_id}/runtime/applications",
                "/api/v1/organizations/{organization_id}/saved-filters/{filter_id}",
                "/api/v1/organizations/{organization_id}/support-grants",
                "/api/v1/organizations/{organization_id}/support-grants/{grant_id}/approve",
                "/api/v1/organizations/{organization_id}/support-grants/{grant_id}/revoke",
                "/api/v1/organizations/{organization_id}/switch",
                "/api/v1/organizations/{organization_id}/transfer-owner",
                "/api/v1/ready",
            ],
        )
        self.assertEqual(payload["info"]["title"], "BusinessOS API")

    def test_api_defaults_to_authenticated_access(self) -> None:
        self.assertEqual(
            settings.REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"],
            ["rest_framework.permissions.IsAuthenticated"],
        )
        anonymous = self.client.get("/api/v1/organizations")
        self.assertEqual(anonymous.status_code, 401)
        self.assertEqual(anonymous.json()["error"]["code"], "AUTH_REQUIRED")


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


def _setup_deployed_settings(
    module: str, *, csrf_origins: str | None
) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["DJANGO_SETTINGS_MODULE"] = module
    env["IDENTITY_MFA_FERNET_KEY"] = settings.IDENTITY_MFA_FERNET_KEY
    env["OBJECT_STORAGE_ENDPOINT"] = "https://objects.example.test"
    env["OBJECT_STORAGE_BUCKET"] = "businessos-staging"
    env["OBJECT_STORAGE_ACCESS_KEY"] = "staging-access"
    env["OBJECT_STORAGE_SECRET_KEY"] = "staging-secret-not-a-placeholder"
    if csrf_origins is None:
        env.pop("CSRF_TRUSTED_ORIGINS", None)
    else:
        env["CSRF_TRUSTED_ORIGINS"] = csrf_origins
    return subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import django; django.setup(); "
                "from django.conf import settings; "
                "print(settings.SESSION_COOKIE_SECURE, settings.CSRF_COOKIE_SECURE, "
                "settings.SECURE_SSL_REDIRECT, ','.join(settings.CSRF_TRUSTED_ORIGINS), "
                "settings.SECURE_PROXY_SSL_HEADER)"
            ),
        ],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )


class DeployedSettingsTests(SimpleTestCase):
    def test_staging_and_production_require_csrf_origins_and_secure_cookies(self) -> None:
        for module in ("config.settings_staging", "config.settings_production"):
            missing = _setup_deployed_settings(module, csrf_origins=None)
            self.assertNotEqual(missing.returncode, 0, module)
            self.assertIn("CSRF_TRUSTED_ORIGINS must be set", missing.stderr)

            loaded = _setup_deployed_settings(module, csrf_origins="https://app.example.test")
            self.assertEqual(loaded.returncode, 0, loaded.stderr)
            self.assertEqual(
                loaded.stdout.strip(),
                "True True True https://app.example.test ('HTTP_X_FORWARDED_PROTO', 'https')",
            )


class OpenApiContractTests(SimpleTestCase):
    def test_generated_schema_matches_committed_contract(self) -> None:
        import json

        generated = SchemaGenerator().get_schema(request=None, public=True)
        committed = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))
        self.assertEqual(generated, committed)

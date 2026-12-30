import os

from django.db import connection
from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APIClient


@override_settings(ROOT_URLCONF="config.urls")
class HealthViewTests(SimpleTestCase):
    def setUp(self) -> None:
        os.environ.setdefault("DJANGO_SECRET_KEY", "test-only-secret")
        self.client = APIClient()

    def test_health_returns_ok(self) -> None:
        response = self.client.get("/api/v1/health", HTTP_X_REQUEST_ID="req-test-01")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")
        self.assertEqual(response.json()["service"], "businessos-api")
        self.assertEqual(response.json()["requestId"], "req-test-01")


@override_settings(ROOT_URLCONF="config.urls")
class ReadyViewTests(TestCase):
    def setUp(self) -> None:
        self.client = APIClient()

    def test_ready_checks_database(self) -> None:
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL is required for readiness integration tests.")
        response = self.client.get("/api/v1/ready", HTTP_X_REQUEST_ID="req-ready-01")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ready")
        self.assertEqual(response.json()["database"], "ok")
        self.assertEqual(response.json()["requestId"], "req-ready-01")

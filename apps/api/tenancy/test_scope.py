from uuid import uuid4

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from identity.models import User
from identity.throttle import RateLimitExceeded, hit_rate_limit
from tenancy.scope import tenant_cache_key, tenant_job_scope, tenant_object_key
from tenancy.throttle import throttle_invite


class TenantScopeHelperTests(SimpleTestCase):
    def test_cache_file_and_job_keys_include_validated_tenant(self) -> None:
        tenant_a = str(uuid4())
        tenant_b = str(uuid4())
        self.assertNotEqual(
            tenant_cache_key(tenant_a, "invite-email", "same@example.com"),
            tenant_cache_key(tenant_b, "invite-email", "same@example.com"),
        )
        self.assertTrue(
            tenant_object_key(tenant_a, "files", "doc.pdf").startswith(f"org/{tenant_a}/")
        )
        self.assertEqual(tenant_job_scope(tenant_a)["organizationId"], tenant_a)
        with self.assertRaises(ValueError):
            tenant_cache_key("not-a-uuid", "invite-email")

    def test_invite_throttle_is_isolated_per_tenant(self) -> None:
        cache.clear()
        tenant_a = str(uuid4())
        tenant_b = str(uuid4())
        with override_settings(TENANCY_INVITE_EMAIL_LIMIT=1, TENANCY_INVITE_IP_LIMIT=50):
            throttle_invite(
                organization_id=tenant_a,
                email="shared@example.com",
                ip_address="203.0.113.10",
            )
            with self.assertRaises(RateLimitExceeded):
                throttle_invite(
                    organization_id=tenant_a,
                    email="shared@example.com",
                    ip_address="203.0.113.10",
                )
            throttle_invite(
                organization_id=tenant_b,
                email="shared@example.com",
                ip_address="203.0.113.10",
            )
        hit_rate_limit("noop", limit=10, window_seconds=60)


class TenantLogScopeTests(TestCase):
    def test_request_log_includes_validated_organization_id(self) -> None:
        password = "synthetic-pass-1"
        user = User.objects.create_user("scope-owner@example.com", password)
        user.email_verified_at = timezone.now()
        user.state = User.State.ACTIVE
        user.save()
        client = APIClient(enforce_csrf_checks=True)
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        login = client.post(
            "/api/v1/auth/login",
            {"email": user.email, "password": password},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        csrf = client.get("/api/v1/auth/csrf")
        client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
        created = client.post(
            "/api/v1/organizations",
            {"name": "Scope Org", "slug": "scope-org"},
            format="json",
        )
        self.assertEqual(created.status_code, 201)
        organization_id = created.json()["organization"]["id"]
        with self.assertLogs("businessos.request", level="INFO") as captured:
            detail = client.get(f"/api/v1/organizations/{organization_id}")
        self.assertEqual(detail.status_code, 200)
        joined = "\n".join(captured.output)
        self.assertIn(organization_id, joined)
        self.assertNotIn(password, joined)

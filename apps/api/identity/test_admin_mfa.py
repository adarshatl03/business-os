from django.core.cache import cache
from django.test import Client, TestCase
from django.utils import timezone

from identity.models import User
from identity.totp import totp_code


def _activate_staff(email: str, password: str) -> User:
    user = User.objects.create_user(email, password)
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.is_staff = True
    user.is_superuser = True
    user.save()
    return user


def _csrf_api_login(client, email: str, password: str):  # type: ignore[no-untyped-def]
    csrf = client.get("/api/v1/auth/csrf")
    return client.post(
        "/api/v1/auth/login",
        {"email": email, "password": password},
        content_type="application/json",
        HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"],
    )


class AdminMfaAndTenantAccessTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.staff = _activate_staff("admin-mfa@example.com", self.password)

    def _enroll_mfa(self, client: Client) -> str:
        login = _csrf_api_login(client, self.staff.email, self.password)
        self.assertEqual(login.status_code, 200)
        csrf = client.get("/api/v1/auth/csrf")
        secret = client.post(
            "/api/v1/auth/mfa/enroll",
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"],
        ).json()["secret"]
        csrf = client.get("/api/v1/auth/csrf")
        confirmed = client.post(
            "/api/v1/auth/mfa/confirm",
            {"code": totp_code(secret)},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"],
        )
        self.assertEqual(confirmed.status_code, 200)
        csrf = client.get("/api/v1/auth/csrf")
        client.post(
            "/api/v1/auth/logout",
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"],
        )
        return secret

    def test_admin_password_login_cannot_bypass_mfa(self) -> None:
        enroll_client = Client()
        self._enroll_mfa(enroll_client)

        admin = Client()
        login_page = admin.get("/admin/login/")
        self.assertEqual(login_page.status_code, 200)
        posted = admin.post(
            "/admin/login/",
            {
                "username": self.staff.email,
                "password": self.password,
                "next": "/admin/",
            },
        )
        self.assertEqual(posted.status_code, 302)
        admin_home = admin.get("/admin/")
        self.assertEqual(admin_home.status_code, 302)
        self.assertIn("/admin/login/", admin_home.headers["Location"])
        self.assertEqual(admin.get("/api/v1/auth/me").status_code, 401)
        self.assertEqual(admin.get("/admin/identity/user/").status_code, 302)

    def test_unenrolled_staff_cannot_open_admin_home(self) -> None:
        admin = Client()
        posted = admin.post(
            "/admin/login/",
            {
                "username": self.staff.email,
                "password": self.password,
                "next": "/admin/",
            },
        )
        self.assertEqual(posted.status_code, 302)
        self.assertEqual(admin.get("/admin/").status_code, 403)
        self.assertEqual(admin.get("/api/v1/organizations").status_code, 403)

    def test_mfa_verified_staff_cannot_open_tenant_admin(self) -> None:
        client = Client()
        secret = self._enroll_mfa(client)
        pending = _csrf_api_login(client, self.staff.email, self.password)
        self.assertEqual(pending.json()["status"], "mfa_required")
        csrf = client.get("/api/v1/auth/csrf")
        verified = client.post(
            "/api/v1/auth/mfa/verify",
            {"challenge": pending.json()["challenge"], "code": totp_code(secret)},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"],
        )
        self.assertEqual(verified.status_code, 200)
        self.assertEqual(client.get("/api/v1/auth/me").status_code, 200)
        self.assertEqual(client.get("/admin/").status_code, 200)
        self.assertEqual(client.get("/admin/identity/user/").status_code, 403)
        self.assertEqual(client.get("/admin/tenancy/organization/").status_code, 403)
        self.assertEqual(client.get("/admin/tenancy/membership/").status_code, 403)
        self.assertEqual(client.get("/admin/tenancy/invitation/").status_code, 403)
        self.assertEqual(client.get("/admin/tenancy/workspace/").status_code, 403)
        self.assertEqual(
            client.get("/admin/tenancy/organizationdeletionrequest/").status_code,
            403,
        )
        self.assertEqual(client.get("/admin/auth/group/").status_code, 404)
        self.assertEqual(client.get("/admin/bootstrap/environmentseed/").status_code, 403)
        self.assertEqual(client.get("/admin/policy/role/").status_code, 403)
        self.assertEqual(client.get("/admin/policy/roleassignment/").status_code, 403)
        self.assertEqual(client.get("/admin/policy/permissionpolicy/").status_code, 403)
        self.assertEqual(client.get("/admin/policy/fieldpermission/").status_code, 403)
        self.assertEqual(client.get("/admin/policy/supportgrant/").status_code, 403)
        self.assertEqual(client.get("/admin/audit/auditevent/").status_code, 403)
        self.assertEqual(client.get("/admin/applications/application/").status_code, 403)
        self.assertEqual(client.get("/admin/applications/applicationversion/").status_code, 403)
        self.assertEqual(client.get("/admin/applications/navigationitem/").status_code, 403)
        self.assertEqual(client.get("/admin/entities/entity/").status_code, 403)
        self.assertEqual(client.get("/admin/entities/entityversion/").status_code, 403)
        self.assertEqual(client.get("/admin/entities/entityfield/").status_code, 403)

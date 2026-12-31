from datetime import timedelta
from uuid import uuid4

from django.core.cache import cache
from django.db import transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from audit.models import AuditEvent
from identity.models import User
from identity.totp import totp_code
from policy.authorization import authorize_support
from policy.models import SupportGrant
from tenancy.db_roles import runtime_connect
from tenancy.models import Membership
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant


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


def _login(client: APIClient, email: str, password: str) -> None:
    response = client.post(
        "/api/v1/auth/login",
        {"email": email, "password": password},
        format="json",
    )
    if response.status_code != 200:
        raise AssertionError(response.content)
    csrf = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])


def _enroll_mfa(client: APIClient) -> str:
    enrolled = client.post("/api/v1/auth/mfa/enroll", format="json")
    if enrolled.status_code != 200:
        raise AssertionError(enrolled.content)
    secret = enrolled.json()["secret"]
    csrf = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
    confirmed = client.post(
        "/api/v1/auth/mfa/confirm",
        {"code": totp_code(secret)},
        format="json",
    )
    if confirmed.status_code != 200:
        raise AssertionError(confirmed.content)
    csrf = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"])
    return secret


class SupportGrantApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("support-owner@example.com", self.password)
        self.operator = _activate_user("support-operator@example.com", self.password, staff=True)
        self.organization = provision_organization(
            actor=self.owner,
            name="Support Org",
            slug="support-org",
        )
        bind_tenant(self.organization)
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        self.operator_client = _csrf_client()
        _login(self.operator_client, self.operator.email, self.password)
        self.operator_secret = _enroll_mfa(self.operator_client)

    def _operator_reauth(self) -> dict[str, str]:
        return {
            "password": self.password,
            "totpCode": totp_code(self.operator_secret),
        }

    def _request_grant(self, *, scope: str = "members") -> str:
        response = self.operator_client.post(
            f"/api/v1/operator/organizations/{self.organization.id}/support-grants",
            {
                "reason": "Investigate synthetic invite delivery",
                "scope": scope,
                "durationMinutes": 30,
                **self._operator_reauth(),
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()["grant"]["id"]

    def _approve(self, grant_id: str) -> None:
        approved = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/support-grants/{grant_id}/approve",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(approved.status_code, 200, approved.content)
        self.assertEqual(approved.json()["grant"]["status"], "active")

    def test_operator_cannot_read_members_without_an_approved_grant(self) -> None:
        denied = self.operator_client.get(
            f"/api/v1/operator/organizations/{self.organization.id}/support-view"
        )
        self.assertEqual(denied.status_code, 403)
        bind_tenant(self.organization)
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="support.access.deny",
                actor=self.operator,
            ).exists()
        )
        self.assertFalse(
            Membership.objects.filter(
                organization=self.organization,
                user=self.operator,
            ).exists()
        )
        owner_blocked = self.owner_client.get(
            f"/api/v1/operator/organizations/{self.organization.id}/support-view"
        )
        self.assertEqual(owner_blocked.status_code, 403)

    def test_owner_approval_allows_scoped_support_view_until_expiry_or_revoke(self) -> None:
        grant_id = self._request_grant()
        pending_view = self.operator_client.get(
            f"/api/v1/operator/organizations/{self.organization.id}/support-view"
        )
        self.assertEqual(pending_view.status_code, 403)

        self._approve(grant_id)
        allowed = self.operator_client.get(
            f"/api/v1/operator/organizations/{self.organization.id}/support-view"
        )
        self.assertEqual(allowed.status_code, 200, allowed.content)
        payload = allowed.json()
        self.assertEqual(payload["grantId"], grant_id)
        self.assertEqual(payload["scope"], "members")
        emails = {member["email"] for member in payload["members"]}
        self.assertEqual(emails, {self.owner.email})
        me = self.operator_client.get("/api/v1/auth/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.json()["user"]["email"], self.operator.email)

        bind_tenant(self.organization)
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="support.grant.request",
                actor=self.operator,
            ).exists()
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="support.grant.approve",
                actor=self.owner,
            ).exists()
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="support.members.read",
                actor=self.operator,
            ).exists()
        )
        grant = SupportGrant.objects.get(pk=grant_id)
        grant.expires_at = timezone.now() - timedelta(minutes=1)
        grant.save(update_fields=["expires_at", "updated_at"])
        expired = self.operator_client.get(
            f"/api/v1/operator/organizations/{self.organization.id}/support-view"
        )
        self.assertEqual(expired.status_code, 403)

        grant_id = self._request_grant()
        self._approve(grant_id)
        revoked = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/support-grants/{grant_id}/revoke",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(revoked.status_code, 200, revoked.content)
        after_revoke = self.operator_client.get(
            f"/api/v1/operator/organizations/{self.organization.id}/support-view"
        )
        self.assertEqual(after_revoke.status_code, 403)

    def test_member_cannot_approve_and_foreign_grant_is_hidden(self) -> None:
        grant_id = self._request_grant()
        member = _activate_user("support-member@example.com", self.password)
        bind_tenant(self.organization)
        Membership.objects.create(
            organization=self.organization,
            user=member,
            role=Membership.Role.MEMBER,
            status=Membership.Status.ACTIVE,
        )
        member_client = _csrf_client()
        _login(member_client, member.email, self.password)
        denied = member_client.post(
            f"/api/v1/organizations/{self.organization.id}/support-grants/{grant_id}/approve",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(denied.status_code, 403)

        other_owner = _activate_user("support-other@example.com", self.password)
        other_org = provision_organization(
            actor=other_owner,
            name="Other Support",
            slug="support-other",
        )
        hidden = self.owner_client.post(
            f"/api/v1/organizations/{other_org.id}/support-grants/{grant_id}/approve",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(hidden.status_code, 404)

        bind_tenant(self.organization)
        self.operator.refresh_from_db()
        members_decision = authorize_support(
            actor=self.operator,
            action="support.records.read",
            organization_id=self.organization.id,
        )
        self.assertFalse(members_decision.allowed)

        missing = self.operator_client.get(f"/api/v1/operator/organizations/{uuid4()}/support-view")
        self.assertEqual(missing.status_code, 404)

        other_view = self.operator_client.get(
            f"/api/v1/operator/organizations/{other_org.id}/support-view"
        )
        self.assertEqual(other_view.status_code, 403)

    def test_records_scope_is_required_for_support_record_reads(self) -> None:
        grant_id = self._request_grant(scope="members")
        self._approve(grant_id)
        bind_tenant(self.organization)
        self.operator.refresh_from_db()
        denied = authorize_support(
            actor=self.operator,
            action="support.records.read",
            organization_id=self.organization.id,
        )
        self.assertFalse(denied.allowed)

        revoked = self.operator_client.post(
            f"/api/v1/organizations/{self.organization.id}/support-grants/{grant_id}/revoke",
            self._operator_reauth(),
            format="json",
        )
        self.assertEqual(revoked.status_code, 200, revoked.content)

        records_id = self._request_grant(scope="records")
        self._approve(records_id)
        bind_tenant(self.organization)
        self.operator.refresh_from_db()
        allowed = authorize_support(
            actor=self.operator,
            action="support.records.read",
            organization_id=self.organization.id,
        )
        self.assertTrue(allowed.allowed)

    def test_duplicate_open_grant_and_invalid_duration_are_rejected(self) -> None:
        self._request_grant()
        duplicate = self.operator_client.post(
            f"/api/v1/operator/organizations/{self.organization.id}/support-grants",
            {
                "reason": "Second synthetic request",
                "scope": "members",
                "durationMinutes": 30,
                **self._operator_reauth(),
            },
            format="json",
        )
        self.assertEqual(duplicate.status_code, 409, duplicate.content)

        invalid = self.operator_client.post(
            f"/api/v1/operator/organizations/{self.organization.id}/support-grants",
            {
                "reason": "Too short",
                "scope": "members",
                "durationMinutes": 4,
                **self._operator_reauth(),
            },
            format="json",
        )
        self.assertEqual(invalid.status_code, 400)


class SupportGrantIsolationTests(TransactionTestCase):
    def setUp(self) -> None:
        self.password = "synthetic-pass-1"
        self.owner_a = _activate_user("support-rls-a@example.com", self.password)
        self.owner_b = _activate_user("support-rls-b@example.com", self.password)
        self.operator = _activate_user(
            "support-rls-operator@example.com",
            self.password,
            staff=True,
        )
        self.org_a = provision_organization(
            actor=self.owner_a,
            name="Support RLS A",
            slug="support-rls-a",
        )
        self.org_b = provision_organization(
            actor=self.owner_b,
            name="Support RLS B",
            slug="support-rls-b",
        )
        with transaction.atomic():
            bind_tenant(self.org_a)
            SupportGrant.objects.create(
                organization=self.org_a,
                operator=self.operator,
                requested_by=self.operator,
                reason="Tenant A synthetic grant",
                scope=SupportGrant.Scope.MEMBERS,
                status=SupportGrant.Status.PENDING,
                duration_minutes=15,
            )
        with transaction.atomic():
            bind_tenant(self.org_b)
            SupportGrant.objects.create(
                organization=self.org_b,
                operator=self.operator,
                requested_by=self.operator,
                reason="Tenant B synthetic grant",
                scope=SupportGrant.Scope.MEMBERS,
                status=SupportGrant.Status.PENDING,
                duration_minutes=15,
            )

    def test_runtime_role_isolates_support_grants_by_tenant(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT count(*) FROM policy_supportgrant")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                cursor.execute("SELECT DISTINCT organization_id FROM policy_supportgrant")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {self.org_a.id})
                cursor.execute(
                    "SELECT id FROM policy_supportgrant WHERE organization_id = %s",
                    [str(self.org_b.id)],
                )
                self.assertEqual(cursor.fetchall(), [])
                conn.rollback()

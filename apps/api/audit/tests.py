import psycopg
from django.core import mail
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone
from rest_framework.test import APIClient

from audit.models import AuditEvent
from audit.redaction import REDACTED
from audit.services import append_audit_event
from identity.models import User
from policy.models import Role, RoleAssignment
from tenancy.db_roles import RUNTIME_ROLE, runtime_connect
from tenancy.models import Membership
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class AuditContractTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("audit-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Audit Org",
            slug="audit-org",
        )
        bind_tenant(self.organization)

    def test_append_stores_required_contract_fields_and_redacts_secrets(self) -> None:
        event = append_audit_event(
            organization=self.organization,
            actor=self.owner,
            target_type="organization",
            target_id=self.organization.id,
            event="organization.settings.update",
            before={"name": "Audit Org", "password": "synthetic-pass-1"},
            after={"name": "Renamed", "token": "invite-secret", "nested": {"csrfToken": "abc"}},
            reason="owner rename",
            request_id="req-audit-0001",
        )
        stored = AuditEvent.objects.get(pk=event.id)
        self.assertEqual(stored.organization_id, self.organization.id)
        self.assertEqual(stored.actor_id, self.owner.id)
        self.assertEqual(stored.target_type, "organization")
        self.assertEqual(stored.target_id, self.organization.id)
        self.assertEqual(stored.event, "organization.settings.update")
        self.assertEqual(stored.request_id, "req-audit-0001")
        self.assertEqual(stored.reason, "owner rename")
        self.assertIsNotNone(stored.occurred_at)
        self.assertEqual(stored.before["password"], REDACTED)
        self.assertEqual(stored.after["token"], REDACTED)
        self.assertEqual(stored.after["nested"]["csrfToken"], REDACTED)
        self.assertEqual(stored.after["name"], "Renamed")

    def test_settings_update_writes_an_audit_event_with_request_id(self) -> None:
        client = APIClient()
        client.force_login(self.owner)
        csrf = client.get("/api/v1/auth/csrf")
        response = client.patch(
            f"/api/v1/organizations/{self.organization.id}",
            {"name": "Audited Org"},
            format="json",
            HTTP_X_CSRFTOKEN=csrf.json()["csrfToken"],
            HTTP_X_REQUEST_ID="req-settings-01",
        )
        self.assertEqual(response.status_code, 200)
        bind_tenant(self.organization)
        event = AuditEvent.objects.get(event="organization.settings.update")
        self.assertEqual(event.actor_id, self.owner.id)
        self.assertEqual(event.request_id, "req-settings-01")
        self.assertEqual(event.before["name"], "Audit Org")
        self.assertEqual(event.after["name"], "Audited Org")
        self.assertNotIn("password", event.after)

    def test_audit_reads_require_auditor_grant_and_redact_secrets(self) -> None:
        member = _activate_user("audit-member@example.com")
        invitation = issue_invitation(
            actor=self.owner,
            organization=self.organization,
            email=member.email,
            role=Membership.Role.MEMBER,
        )
        body = mail.outbox[-1].body
        token = [line.strip() for line in body.splitlines() if line.strip()][2]
        membership = accept_invitation(
            actor=member,
            invitation_id=invitation.id,
            raw_token=token,
        )
        bind_tenant(self.organization)
        append_audit_event(
            organization=self.organization,
            actor=self.owner,
            target_type="organization",
            target_id=self.organization.id,
            event="organization.settings.update",
            after={"name": "Audit Org", "password": "should-not-leak"},
            request_id="req-read-0001",
        )

        client = APIClient()
        client.force_login(self.owner)
        owner_denied = client.get(f"/api/v1/organizations/{self.organization.id}/audit-events")
        self.assertEqual(owner_denied.status_code, 403)

        client.force_login(member)
        member_denied = client.get(f"/api/v1/organizations/{self.organization.id}/audit-events")
        self.assertEqual(member_denied.status_code, 403)

        bind_tenant(self.organization)
        auditor = Role.objects.get(organization=self.organization, key="auditor")
        RoleAssignment.objects.create(
            organization=self.organization,
            membership=membership,
            role=auditor,
        )
        allowed = client.get(f"/api/v1/organizations/{self.organization.id}/audit-events")
        self.assertEqual(allowed.status_code, 200)
        events = allowed.json()["events"]
        self.assertGreaterEqual(len(events), 1)
        secret_event = next(item for item in events if item["requestId"] == "req-read-0001")
        self.assertEqual(secret_event["after"]["password"], REDACTED)
        self.assertEqual(secret_event["after"]["name"], "Audit Org")

        other_owner = _activate_user("audit-other@example.com")
        other_org = provision_organization(
            actor=other_owner,
            name="Other Audit",
            slug="audit-other",
        )
        hidden = client.get(f"/api/v1/organizations/{other_org.id}/audit-events")
        self.assertEqual(hidden.status_code, 404)

    def test_audit_rows_cannot_be_updated_or_deleted_through_the_model(self) -> None:
        event = append_audit_event(
            organization=self.organization,
            actor=self.owner,
            target_type="organization",
            target_id=self.organization.id,
            event="organization.close",
            request_id="req-immutable-1",
        )
        event.reason = "tamper"
        with self.assertRaises(ValidationError):
            event.save()
        with self.assertRaises(ValidationError):
            event.delete()
        stored = AuditEvent.objects.get(pk=event.id)
        self.assertEqual(stored.reason, "")


class AuditIsolationTests(TransactionTestCase):
    def setUp(self) -> None:
        self.owner_a = _activate_user("audit-a@example.com")
        self.owner_b = _activate_user("audit-b@example.com")
        self.org_a = provision_organization(
            actor=self.owner_a,
            name="Shared Label",
            slug="audit-tenant-a",
        )
        self.org_b = provision_organization(
            actor=self.owner_b,
            name="Shared Label",
            slug="audit-tenant-b",
        )
        with transaction.atomic():
            bind_tenant(self.org_a)
            append_audit_event(
                organization=self.org_a,
                actor=self.owner_a,
                target_type="organization",
                target_id=self.org_a.id,
                event="organization.export",
                request_id="req-tenant-a1",
            )
        with transaction.atomic():
            bind_tenant(self.org_b)
            append_audit_event(
                organization=self.org_b,
                actor=self.owner_b,
                target_type="organization",
                target_id=self.org_b.id,
                event="organization.export",
                request_id="req-tenant-b1",
            )

    def test_runtime_role_isolates_audit_rows_by_tenant(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT count(*) FROM audit_auditevent")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                cursor.execute("SELECT request_id FROM audit_auditevent")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {"req-tenant-a1"})
                cursor.execute(
                    "SELECT id FROM audit_auditevent WHERE organization_id = %s",
                    [str(self.org_b.id)],
                )
                self.assertEqual(cursor.fetchall(), [])
                conn.rollback()

    def test_runtime_role_cannot_update_or_delete_audit_rows(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    c.relrowsecurity,
                    c.relforcerowsecurity,
                    pg_get_userbyid(c.relowner)
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public' AND c.relname = 'audit_auditevent'
                """
            )
            enabled, forced, owner = cursor.fetchone()
        self.assertTrue(enabled)
        self.assertTrue(forced)
        self.assertNotEqual(owner, RUNTIME_ROLE)

        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    cursor.execute("UPDATE audit_auditevent SET reason = 'tamper'")
                conn.rollback()
                cursor.execute("BEGIN")
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    cursor.execute("DELETE FROM audit_auditevent")
                conn.rollback()

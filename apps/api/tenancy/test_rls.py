from threading import Thread
from uuid import uuid4

import psycopg
from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from identity.models import User
from tenancy.db_roles import RUNTIME_ROLE, grant_runtime_on_current_database, runtime_connect
from tenancy.models import Membership, OrganizationDeletionRequest, Workspace
from tenancy.testing import bind_tenant, create_organization


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class TenantConstraintCatalogTests(TestCase):
    def test_tenant_owned_tables_expose_composite_organization_id_keys(self) -> None:
        expected = {
            "tenancy_membership_org_id_uniq",
            "tenancy_invitation_org_id_uniq",
            "tenancy_workspace_org_id_uniq",
            "tenancy_deletion_org_id_uniq",
        }
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT c.conname
                FROM pg_constraint c
                JOIN pg_class t ON t.oid = c.conrelid
                JOIN pg_namespace n ON n.oid = t.relnamespace
                WHERE n.nspname = 'public'
                  AND c.contype = 'u'
                  AND t.relname = ANY(%s)
                """,
                [
                    [
                        "tenancy_invitation",
                        "tenancy_membership",
                        "tenancy_organizationdeletionrequest",
                        "tenancy_workspace",
                    ]
                ],
            )
            names = {row[0] for row in cursor.fetchall()}
        self.assertTrue(expected.issubset(names))


class TenantRlsTests(TransactionTestCase):
    def setUp(self) -> None:
        grant_runtime_on_current_database()
        self.owner_a = _activate_user("rls-a@example.com")
        self.owner_b = _activate_user("rls-b@example.com")
        with transaction.atomic():
            self.org_a = create_organization(name="Tenant A", slug="rls-tenant-a")
            self.workspace_a = Workspace.objects.create(
                organization=self.org_a, name="Default", is_default=True
            )
            Membership.objects.create(
                organization=self.org_a,
                user=self.owner_a,
                role=Membership.Role.OWNER,
                status=Membership.Status.ACTIVE,
            )
            OrganizationDeletionRequest.objects.create(
                organization=self.org_a,
                requested_by=self.owner_a,
            )
        with transaction.atomic():
            self.org_b = create_organization(name="Tenant B", slug="rls-tenant-b")
            self.workspace_b = Workspace.objects.create(
                organization=self.org_b, name="Default", is_default=True
            )
            Membership.objects.create(
                organization=self.org_b,
                user=self.owner_b,
                role=Membership.Role.OWNER,
                status=Membership.Status.ACTIVE,
            )
            OrganizationDeletionRequest.objects.create(
                organization=self.org_b,
                requested_by=self.owner_b,
            )

    def test_runtime_role_cannot_bypass_rls(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT rolsuper, rolbypassrls
                FROM pg_roles
                WHERE rolname = %s
                """,
                [RUNTIME_ROLE],
            )
            rolsuper, rolbypassrls = cursor.fetchone()
            self.assertFalse(rolsuper)
            self.assertFalse(rolbypassrls)
            cursor.execute(
                """
                SELECT c.relname,
                       c.relrowsecurity,
                       c.relforcerowsecurity,
                       pg_get_userbyid(c.relowner)
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public'
                  AND c.relname = ANY(%s)
                ORDER BY c.relname
                """,
                [
                    [
                        "tenancy_invitation",
                        "tenancy_membership",
                        "tenancy_organization",
                        "tenancy_organizationdeletionrequest",
                        "tenancy_workspace",
                    ]
                ],
            )
            rows = cursor.fetchall()
        self.assertEqual(len(rows), 5)
        for _name, enabled, forced, owner in rows:
            self.assertTrue(enabled)
            self.assertTrue(forced)
            self.assertNotEqual(owner, RUNTIME_ROLE)

    def test_runtime_role_sees_no_rows_without_tenant_context(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("SELECT count(*) FROM tenancy_membership")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM tenancy_workspace")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM tenancy_organization")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM tenancy_invitation")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM tenancy_organizationdeletionrequest")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM policy_role")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM policy_roleassignment")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM policy_permissionpolicy")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM policy_fieldpermission")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM policy_supportgrant")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM audit_auditevent")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM applications_application")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM applications_applicationversion")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM applications_navigationitem")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM applications_schemamigrationpreview")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM applications_schemamigrationrun")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM entities_entity")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM entities_entityversion")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM entities_entityfield")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM entities_entityfieldoption")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM forms_form")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM forms_formversion")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM views_view")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM views_viewversion")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM records_entityrecord")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM records_recordlink")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM records_recorduniquevalue")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM records_recordsequence")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM records_idempotencyreceipt")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM records_recordrevision")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM records_savedfilter")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM records_importpreview")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM records_importjob")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM records_exportartifact")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM files_storedfile")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT count(*) FROM files_recordattachment")
                self.assertEqual(cursor.fetchone()[0], 0)

    def test_runtime_role_isolates_tenants_and_rejects_foreign_writes(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                cursor.execute("SELECT organization_id FROM tenancy_membership")
                membership_orgs = {row[0] for row in cursor.fetchall()}
                self.assertEqual(membership_orgs, {self.org_a.id})
                cursor.execute("SELECT organization_id FROM tenancy_workspace")
                workspace_orgs = {row[0] for row in cursor.fetchall()}
                self.assertEqual(workspace_orgs, {self.org_a.id})
                cursor.execute("SELECT organization_id FROM tenancy_organizationdeletionrequest")
                deletion_orgs = {row[0] for row in cursor.fetchall()}
                self.assertEqual(deletion_orgs, {self.org_a.id})
                cursor.execute(
                    "UPDATE tenancy_workspace SET name = 'Hijacked' WHERE id = %s",
                    [str(self.workspace_b.id)],
                )
                self.assertEqual(cursor.rowcount, 0)
                with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                    cursor.execute(
                        """
                        INSERT INTO tenancy_workspace (
                            id, organization_id, name, is_default, created_at, updated_at
                        )
                        VALUES (%s, %s, 'Foreign', false, now(), now())
                        """,
                        [str(uuid4()), str(self.org_b.id)],
                    )
                conn.rollback()
        with transaction.atomic():
            bind_tenant(self.org_b)
            self.workspace_b.refresh_from_db()
        self.assertEqual(self.workspace_b.name, "Default")

    def test_runtime_role_user_context_lists_only_own_memberships(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT set_config('app.user_id', %s, true)", [str(self.owner_a.id)])
                cursor.execute("SELECT organization_id FROM tenancy_membership")
                membership_orgs = {row[0] for row in cursor.fetchall()}
                self.assertEqual(membership_orgs, {self.org_a.id})
                cursor.execute("SELECT id FROM tenancy_organization")
                organization_ids = {row[0] for row in cursor.fetchall()}
                self.assertEqual(organization_ids, {self.org_a.id})
                cursor.execute(
                    "UPDATE tenancy_organization SET name = 'Hijacked' WHERE id = %s",
                    [str(self.org_a.id)],
                )
                self.assertEqual(cursor.rowcount, 0)
                cursor.execute(
                    "DELETE FROM tenancy_organization WHERE id = %s", [str(self.org_a.id)]
                )
                self.assertEqual(cursor.rowcount, 0)
                conn.rollback()
        with transaction.atomic():
            bind_tenant(self.org_a)
            self.org_a.refresh_from_db()
        self.assertEqual(self.org_a.name, "Tenant A")

    def test_runtime_connection_reuse_does_not_keep_previous_tenant(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                cursor.execute("SELECT count(*) FROM tenancy_membership")
                self.assertEqual(cursor.fetchone()[0], 1)
                cursor.execute("COMMIT")
                cursor.execute("BEGIN")
                cursor.execute("SELECT count(*) FROM tenancy_membership")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_b.id)])
                cursor.execute("SELECT organization_id FROM tenancy_membership")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {self.org_b.id})
                cursor.execute("COMMIT")

    def test_simultaneous_runtime_connections_keep_separate_tenant_context(self) -> None:
        results: dict[str, set] = {}
        errors: list[BaseException] = []

        def read_memberships(organization_id, key: str) -> None:
            try:
                with runtime_connect() as conn:
                    with conn.cursor() as cursor:
                        cursor.execute("BEGIN")
                        cursor.execute(
                            "SELECT set_config('app.tenant_id', %s, true)",
                            [str(organization_id)],
                        )
                        cursor.execute("SELECT organization_id FROM tenancy_membership")
                        results[key] = {row[0] for row in cursor.fetchall()}
                        cursor.execute("COMMIT")
            except BaseException as exc:  # noqa: BLE001
                errors.append(exc)

        thread_a = Thread(target=read_memberships, args=(self.org_a.id, "a"))
        thread_b = Thread(target=read_memberships, args=(self.org_b.id, "b"))
        thread_a.start()
        thread_b.start()
        thread_a.join()
        thread_b.join()
        self.assertEqual(errors, [])
        self.assertEqual(results["a"], {self.org_a.id})
        self.assertEqual(results["b"], {self.org_b.id})

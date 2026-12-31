from uuid import uuid4

import psycopg
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from applications.models import Application, ApplicationVersion, NavigationItem
from applications.snapshot import empty_manifest, manifest_checksum
from identity.models import User
from tenancy.db_roles import RUNTIME_ROLE, grant_runtime_on_current_database, runtime_connect
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


class ApplicationModelTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("app-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="App Org",
            slug="app-org",
        )
        bind_tenant(self.organization)
        self.workspace = Workspace.objects.get(organization=self.organization, is_default=True)

    def _create_application(self, **overrides) -> Application:  # type: ignore[no-untyped-def]
        values = {
            "organization": self.organization,
            "workspace": self.workspace,
            "name": "Requests",
            "slug": "requests",
        }
        values.update(overrides)
        application = Application(**values)
        application.full_clean()
        application.save()
        return application

    def test_create_draft_application_on_default_workspace(self) -> None:
        application = self._create_application()
        self.assertEqual(application.status, Application.Status.DRAFT)
        self.assertEqual(application.draft_revision, 1)
        self.assertIsNone(application.active_version_id)
        self.assertEqual(application.workspace_id, self.workspace.id)

    def test_duplicate_slug_in_same_organization_is_rejected(self) -> None:
        self._create_application()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Application.objects.create(
                    organization=self.organization,
                    workspace=self.workspace,
                    name="Other",
                    slug="requests",
                )

    def test_published_version_is_immutable_and_draft_stays_separate(self) -> None:
        application = self._create_application()
        version = ApplicationVersion(
            organization=self.organization,
            application=application,
            sequence=1,
            published_by=self.owner,
            published_at=timezone.now(),
        )
        version.manifest = empty_manifest(
            application_id=application.id,
            application_version_id=version.id,
        )
        version.checksum = manifest_checksum(version.manifest)
        version.full_clean()
        version.save()
        application.status = Application.Status.PUBLISHED
        application.active_version = version
        application.full_clean()
        application.save()

        application.name = "Requests draft"
        application.draft_revision = 2
        application.save()
        version.refresh_from_db()
        self.assertEqual(version.manifest["applicationId"], str(application.id))
        self.assertEqual(application.name, "Requests draft")
        self.assertEqual(application.active_version_id, version.id)

        version.checksum = "sha256:mutated"
        with self.assertRaises(ValidationError):
            version.save()
        with self.assertRaises(ValidationError):
            version.delete()

    def test_active_version_must_belong_to_the_same_application(self) -> None:
        first = self._create_application()
        second = self._create_application(name="Vendors", slug="vendors")
        version = ApplicationVersion(
            organization=self.organization,
            application=second,
            sequence=1,
            published_at=timezone.now(),
        )
        version.manifest = empty_manifest(
            application_id=second.id,
            application_version_id=version.id,
        )
        version.checksum = manifest_checksum(version.manifest)
        version.save()
        first.status = Application.Status.PUBLISHED
        first.active_version = version
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                first.save()

    def test_navigation_order_is_unique_per_application(self) -> None:
        application = self._create_application()
        NavigationItem.objects.create(
            organization=self.organization,
            application=application,
            label="Open requests",
            sort_order=10,
            target_entity_id=uuid4(),
            target_view_id=uuid4(),
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                NavigationItem.objects.create(
                    organization=self.organization,
                    application=application,
                    label="Closed requests",
                    sort_order=10,
                )

    def test_cannot_attach_foreign_workspace(self) -> None:
        other_owner = _activate_user("app-other@example.com")
        other = provision_organization(
            actor=other_owner,
            name="Other Org",
            slug="app-other",
        )
        bind_tenant(other)
        foreign_workspace = Workspace.objects.get(organization=other, is_default=True)
        bind_tenant(self.organization)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Application.objects.create(
                    organization=self.organization,
                    workspace=foreign_workspace,
                    name="Stolen",
                    slug="stolen",
                )


class ApplicationIsolationTests(TransactionTestCase):
    def setUp(self) -> None:
        grant_runtime_on_current_database()
        self.owner_a = _activate_user("app-a@example.com")
        self.owner_b = _activate_user("app-b@example.com")
        self.org_a = provision_organization(
            actor=self.owner_a,
            name="Shared Label",
            slug="app-tenant-a",
        )
        self.org_b = provision_organization(
            actor=self.owner_b,
            name="Shared Label",
            slug="app-tenant-b",
        )
        with transaction.atomic():
            bind_tenant(self.org_a)
            workspace_a = Workspace.objects.get(organization=self.org_a, is_default=True)
            self.app_a = Application.objects.create(
                organization=self.org_a,
                workspace=workspace_a,
                name="Requests",
                slug="requests",
            )
            NavigationItem.objects.create(
                organization=self.org_a,
                application=self.app_a,
                label="Requests",
                sort_order=0,
            )
        with transaction.atomic():
            bind_tenant(self.org_b)
            workspace_b = Workspace.objects.get(organization=self.org_b, is_default=True)
            self.app_b = Application.objects.create(
                organization=self.org_b,
                workspace=workspace_b,
                name="Requests",
                slug="requests",
            )

    def test_runtime_role_isolates_application_rows_by_tenant(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT count(*) FROM applications_application")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                cursor.execute("SELECT DISTINCT organization_id FROM applications_application")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {self.org_a.id})
                cursor.execute("SELECT DISTINCT organization_id FROM applications_navigationitem")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {self.org_a.id})
                cursor.execute(
                    "SELECT id FROM applications_application WHERE organization_id = %s",
                    [str(self.org_b.id)],
                )
                self.assertEqual(cursor.fetchall(), [])
                conn.rollback()

    def test_runtime_role_cannot_update_published_versions(self) -> None:
        with transaction.atomic():
            bind_tenant(self.org_a)
            version = ApplicationVersion(
                organization=self.org_a,
                application=self.app_a,
                sequence=1,
                published_at=timezone.now(),
            )
            version.manifest = empty_manifest(
                application_id=self.app_a.id,
                application_version_id=version.id,
            )
            version.checksum = manifest_checksum(version.manifest)
            version.save()
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                with self.assertRaises(psycopg.Error):
                    cursor.execute(
                        "UPDATE applications_applicationversion SET checksum = %s WHERE id = %s",
                        ["sha256:mutated", str(version.id)],
                    )
                conn.rollback()

    def test_runtime_tables_force_rls_and_are_not_owned_by_runtime_role(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    c.relname,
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
                        "applications_application",
                        "applications_applicationversion",
                        "applications_navigationitem",
                        "applications_schemamigrationpreview",
                        "applications_schemamigrationrun",
                    ]
                ],
            )
            rows = cursor.fetchall()
        self.assertEqual(len(rows), 5)
        for _name, enabled, forced, owner in rows:
            self.assertTrue(enabled)
            self.assertTrue(forced)
            self.assertNotEqual(owner, RUNTIME_ROLE)

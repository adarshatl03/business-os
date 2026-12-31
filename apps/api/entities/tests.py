from uuid import uuid4

import psycopg
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField, EntityFieldOption, EntityVersion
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


class EntityModelTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("entity-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Entity Org",
            slug="entity-org",
        )
        bind_tenant(self.organization)
        workspace = Workspace.objects.get(organization=self.organization, is_default=True)
        self.application = Application.objects.create(
            organization=self.organization,
            workspace=workspace,
            name="Requests",
            slug="requests",
        )

    def _create_entity(self, **overrides) -> Entity:  # type: ignore[no-untyped-def]
        values = {
            "organization": self.organization,
            "application": self.application,
            "name": "Request",
            "alias": "request",
        }
        values.update(overrides)
        entity = Entity(**values)
        entity.full_clean()
        entity.save()
        return entity

    def test_create_entity_generates_stable_id_and_unique_alias(self) -> None:
        entity = self._create_entity()
        self.assertEqual(entity.status, Entity.Status.ACTIVE)
        self.assertEqual(entity.draft_revision, 1)
        original_id = entity.id
        entity.name = "Purchase request"
        entity.save()
        entity.refresh_from_db()
        self.assertEqual(entity.id, original_id)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Entity.objects.create(
                    organization=self.organization,
                    application=self.application,
                    name="Other",
                    alias="request",
                )

    def test_archived_alias_is_not_reused(self) -> None:
        entity = self._create_entity()
        entity.status = Entity.Status.ARCHIVED
        entity.save()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Entity.objects.create(
                    organization=self.organization,
                    application=self.application,
                    name="Replacement",
                    alias="request",
                )

    def test_field_ids_are_generated_and_aliases_stay_unique_after_archive(self) -> None:
        entity = self._create_entity()
        field = EntityField(
            organization=self.organization,
            entity=entity,
            alias="amount",
            label="Amount",
            field_type=EntityField.FieldType.CURRENCY,
        )
        field.full_clean()
        field.save()
        original_id = field.id
        field.alias = "total"
        with self.assertRaises(ValidationError):
            field.save()
        field.refresh_from_db()
        self.assertEqual(field.id, original_id)
        self.assertEqual(field.alias, "amount")
        field.field_type = EntityField.FieldType.TEXT
        with self.assertRaises(ValidationError):
            field.save()
        field.refresh_from_db()
        self.assertEqual(field.field_type, EntityField.FieldType.CURRENCY)
        field.status = EntityField.Status.ARCHIVED
        field.save()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                EntityField.objects.create(
                    organization=self.organization,
                    entity=entity,
                    alias="amount",
                    label="Amount again",
                )

    def test_published_entity_version_is_immutable_and_draft_stays_separate(self) -> None:
        entity = self._create_entity()
        version = EntityVersion(
            organization=self.organization,
            entity=entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:entity-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        version.full_clean()
        version.save()
        entity.active_version = version
        entity.full_clean()
        entity.save()
        entity.name = "Draft name"
        entity.draft_revision = 2
        entity.save()
        version.refresh_from_db()
        self.assertEqual(version.schema["alias"], "request")
        version.checksum = "sha256:mutated"
        with self.assertRaises(ValidationError):
            version.save()
        with self.assertRaises(ValidationError):
            version.delete()

    def test_cannot_attach_foreign_application(self) -> None:
        other_owner = _activate_user("entity-other@example.com")
        other = provision_organization(
            actor=other_owner,
            name="Other Org",
            slug="entity-other",
        )
        bind_tenant(other)
        workspace = Workspace.objects.get(organization=other, is_default=True)
        foreign_app = Application.objects.create(
            organization=other,
            workspace=workspace,
            name="Stolen",
            slug="stolen",
        )
        bind_tenant(self.organization)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Entity.objects.create(
                    organization=self.organization,
                    application=foreign_app,
                    name="Leak",
                    alias="leak",
                )

    def test_active_version_must_belong_to_the_same_entity(self) -> None:
        first = self._create_entity()
        second = self._create_entity(name="Vendor", alias="vendor")
        version = EntityVersion.objects.create(
            organization=self.organization,
            entity=second,
            sequence=1,
            schema={"alias": "vendor"},
            checksum="sha256:vendor-1",
            published_at=timezone.now(),
        )
        first.active_version = version
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                first.save()


class EntityIsolationTests(TransactionTestCase):
    def setUp(self) -> None:
        grant_runtime_on_current_database()
        self.owner_a = _activate_user("entity-a@example.com")
        self.owner_b = _activate_user("entity-b@example.com")
        self.org_a = provision_organization(
            actor=self.owner_a,
            name="Shared Label",
            slug="entity-tenant-a",
        )
        self.org_b = provision_organization(
            actor=self.owner_b,
            name="Shared Label",
            slug="entity-tenant-b",
        )
        with transaction.atomic():
            bind_tenant(self.org_a)
            workspace_a = Workspace.objects.get(organization=self.org_a, is_default=True)
            app_a = Application.objects.create(
                organization=self.org_a,
                workspace=workspace_a,
                name="Requests",
                slug="requests",
            )
            self.entity_a = Entity.objects.create(
                organization=self.org_a,
                application=app_a,
                name="Request",
                alias="request",
            )
            EntityField.objects.create(
                organization=self.org_a,
                entity=self.entity_a,
                alias="amount",
                label="Amount",
            )
            department_a = EntityField.objects.create(
                organization=self.org_a,
                entity=self.entity_a,
                alias="department",
                label="Department",
                field_type=EntityField.FieldType.DROPDOWN,
            )
            EntityFieldOption.objects.create(
                organization=self.org_a,
                field=department_a,
                label="Operations",
                sort_order=0,
            )
        with transaction.atomic():
            bind_tenant(self.org_b)
            workspace_b = Workspace.objects.get(organization=self.org_b, is_default=True)
            app_b = Application.objects.create(
                organization=self.org_b,
                workspace=workspace_b,
                name="Requests",
                slug="requests",
            )
            entity_b = Entity.objects.create(
                organization=self.org_b,
                application=app_b,
                name="Request",
                alias="request",
            )
            department_b = EntityField.objects.create(
                organization=self.org_b,
                entity=entity_b,
                alias="department",
                label="Department",
                field_type=EntityField.FieldType.DROPDOWN,
            )
            EntityFieldOption.objects.create(
                organization=self.org_b,
                field=department_b,
                label="Operations",
                sort_order=0,
            )

    def test_runtime_role_isolates_entity_rows_by_tenant(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT count(*) FROM entities_entity")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                cursor.execute("SELECT DISTINCT organization_id FROM entities_entity")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {self.org_a.id})
                cursor.execute("SELECT DISTINCT organization_id FROM entities_entityfield")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {self.org_a.id})
                cursor.execute("SELECT DISTINCT organization_id FROM entities_entityfieldoption")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {self.org_a.id})
                cursor.execute(
                    "SELECT id FROM entities_entity WHERE organization_id = %s",
                    [str(self.org_b.id)],
                )
                self.assertEqual(cursor.fetchall(), [])
                conn.rollback()

    def test_runtime_role_cannot_update_published_entity_versions(self) -> None:
        with transaction.atomic():
            bind_tenant(self.org_a)
            version = EntityVersion.objects.create(
                organization=self.org_a,
                entity=self.entity_a,
                sequence=1,
                schema={"alias": "request"},
                checksum="sha256:a-1",
                published_at=timezone.now(),
            )
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                with self.assertRaises(psycopg.Error):
                    cursor.execute(
                        "UPDATE entities_entityversion SET checksum = %s WHERE id = %s",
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
                        "entities_entity",
                        "entities_entityfield",
                        "entities_entityfieldoption",
                        "entities_entityversion",
                    ]
                ],
            )
            rows = cursor.fetchall()
        self.assertEqual(len(rows), 4)
        for _name, enabled, forced, owner in rows:
            self.assertTrue(enabled)
            self.assertTrue(forced)
            self.assertNotEqual(owner, RUNTIME_ROLE)

    def test_guessed_foreign_entity_id_is_hidden(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                cursor.execute("SELECT id FROM entities_entity WHERE id = %s", [str(uuid4())])
                self.assertEqual(cursor.fetchall(), [])
                conn.rollback()

from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityVersion
from identity.models import User
from records.models import EntityRecord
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


class EntityRecordModelTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("record-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Record Org",
            slug="record-org",
        )
        bind_tenant(self.organization)
        workspace = Workspace.objects.get(organization=self.organization, is_default=True)
        self.application = Application.objects.create(
            organization=self.organization,
            workspace=workspace,
            name="Requests",
            slug="requests",
        )
        self.entity = Entity.objects.create(
            organization=self.organization,
            application=self.application,
            name="Request",
            alias="request",
        )
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:record-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.other_entity = Entity.objects.create(
            organization=self.organization,
            application=self.application,
            name="Vendor",
            alias="vendor",
        )
        self.other_schema = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.other_entity,
            sequence=1,
            schema={"alias": "vendor", "fields": []},
            checksum="sha256:vendor-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )

    def test_record_persists_json_payload_version_and_soft_delete(self) -> None:
        record = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data={"title": "Paper"},
            created_by=self.owner,
            updated_by=self.owner,
        )
        original_id = record.id
        record.refresh_from_db()
        self.assertEqual(record.id, original_id)
        self.assertEqual(record.data, {"title": "Paper"})
        self.assertEqual(record.record_version, 1)
        self.assertIsNone(record.deleted_at)
        record.deleted_at = timezone.now()
        record.record_version = 2
        record.save()
        record.refresh_from_db()
        self.assertEqual(record.id, original_id)
        self.assertEqual(record.record_version, 2)
        self.assertIsNotNone(record.deleted_at)
        self.assertTrue(EntityRecord.objects.filter(pk=original_id).exists())

    def test_invalid_payload_schema_and_tenant_links_are_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            EntityRecord.objects.create(
                organization=self.organization,
                entity=self.entity,
                schema_version=self.schema_version,
                data=["not-an-object"],
            )
        with self.assertRaises(ValidationError):
            EntityRecord.objects.create(
                organization=self.organization,
                entity=self.entity,
                schema_version=self.other_schema,
                data={},
            )
        other_owner = _activate_user("record-other@example.com")
        other_org = provision_organization(
            actor=other_owner,
            name="Other Record Org",
            slug="other-record-org",
        )
        bind_tenant(other_org)
        other_workspace = Workspace.objects.get(organization=other_org, is_default=True)
        other_application = Application.objects.create(
            organization=other_org,
            workspace=other_workspace,
            name="Requests",
            slug="requests",
        )
        foreign_entity = Entity.objects.create(
            organization=other_org,
            application=other_application,
            name="Request",
            alias="request",
        )
        foreign_schema = EntityVersion.objects.create(
            organization=other_org,
            entity=foreign_entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:foreign-1",
            published_by=other_owner,
            published_at=timezone.now(),
        )
        bind_tenant(self.organization)
        with self.assertRaises(ValidationError):
            EntityRecord(
                organization=self.organization,
                entity=foreign_entity,
                schema_version=foreign_schema,
                data={},
            ).full_clean()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                EntityRecord.objects.bulk_create(
                    [
                        EntityRecord(
                            organization=self.organization,
                            entity=self.entity,
                            schema_version=self.schema_version,
                            data={},
                            record_version=0,
                        )
                    ]
                )


class EntityRecordIsolationTests(TransactionTestCase):
    def setUp(self) -> None:
        grant_runtime_on_current_database()
        self.owner_a = _activate_user("record-a@example.com")
        self.owner_b = _activate_user("record-b@example.com")
        self.org_a = provision_organization(
            actor=self.owner_a,
            name="Shared Label",
            slug="record-tenant-a",
        )
        self.org_b = provision_organization(
            actor=self.owner_b,
            name="Shared Label",
            slug="record-tenant-b",
        )
        self.record_a = self._create_record(self.org_a, self.owner_a, "record-a-1")
        self._create_record(self.org_b, self.owner_b, "record-b-1")

    def _create_record(self, organization, owner, checksum: str) -> EntityRecord:  # type: ignore[no-untyped-def]
        with transaction.atomic():
            bind_tenant(organization)
            workspace = Workspace.objects.get(organization=organization, is_default=True)
            application = Application.objects.create(
                organization=organization,
                workspace=workspace,
                name="Requests",
                slug="requests",
            )
            entity = Entity.objects.create(
                organization=organization,
                application=application,
                name="Request",
                alias="request",
            )
            schema_version = EntityVersion.objects.create(
                organization=organization,
                entity=entity,
                sequence=1,
                schema={"alias": "request", "fields": []},
                checksum=checksum,
                published_by=owner,
                published_at=timezone.now(),
            )
            return EntityRecord.objects.create(
                organization=organization,
                entity=entity,
                schema_version=schema_version,
                data={"title": "Paper"},
                created_by=owner,
                updated_by=owner,
            )

    def test_runtime_role_isolates_record_rows_by_tenant(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT count(*) FROM records_entityrecord")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                cursor.execute("SELECT DISTINCT organization_id FROM records_entityrecord")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {self.org_a.id})
                cursor.execute(
                    "SELECT id FROM records_entityrecord WHERE organization_id = %s",
                    [str(self.org_b.id)],
                )
                self.assertEqual(cursor.fetchall(), [])
                conn.rollback()

    def test_runtime_tables_force_rls_and_are_not_owned_by_runtime_role(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    c.relrowsecurity,
                    c.relforcerowsecurity,
                    pg_get_userbyid(c.relowner)
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public'
                  AND c.relname = 'records_entityrecord'
                """
            )
            row = cursor.fetchone()
        self.assertIsNotNone(row)
        enabled, forced, owner = row
        self.assertTrue(enabled)
        self.assertTrue(forced)
        self.assertNotEqual(owner, RUNTIME_ROLE)

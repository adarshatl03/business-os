from datetime import timedelta
from uuid import uuid4

import psycopg
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from files.models import RecordAttachment, StoredFile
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


class FileMetadataTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("file-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="File Org",
            slug="file-org",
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
            checksum="sha256:file-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.attachment_field = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="documents",
            label="Documents",
            field_type=EntityField.FieldType.ATTACHMENT,
            configuration={},
        )
        self.title_field = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
        )
        self.record = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data={},
            created_by=self.owner,
            updated_by=self.owner,
        )

    def _pending_file(self, **overrides) -> StoredFile:
        values = {
            "organization": self.organization,
            "uploaded_by": self.owner,
            "object_key": f"org/{self.organization.id}/files/{uuid4()}",
            "original_filename": "invoice.pdf",
            "content_type": "application/pdf",
            "classification": StoredFile.Classification.STANDARD,
            "size_bytes": 0,
            "status": StoredFile.Status.PENDING,
            "scan_status": StoredFile.ScanStatus.PENDING,
            "retain_until": timezone.now() + timedelta(days=30),
        }
        values.update(overrides)
        return StoredFile.objects.create(**values)

    def _ready_file(self, **overrides) -> StoredFile:
        values = {
            "size_bytes": 12,
            "checksum": "sha256:ready-file",
            "status": StoredFile.Status.READY,
            "scan_status": StoredFile.ScanStatus.CLEAN,
        }
        values.update(overrides)
        return self._pending_file(**values)

    def test_file_persists_tenant_uploader_classification_size_checksum_status_and_retention(
        self,
    ) -> None:
        stored = self._ready_file(
            classification=StoredFile.Classification.SENSITIVE,
            size_bytes=2048,
            checksum="sha256:invoice",
        )
        stored.refresh_from_db()
        self.assertEqual(stored.organization_id, self.organization.id)
        self.assertEqual(stored.uploaded_by_id, self.owner.id)
        self.assertEqual(stored.classification, StoredFile.Classification.SENSITIVE)
        self.assertEqual(stored.size_bytes, 2048)
        self.assertEqual(stored.checksum, "sha256:invoice")
        self.assertEqual(stored.status, StoredFile.Status.READY)
        self.assertEqual(stored.scan_status, StoredFile.ScanStatus.CLEAN)
        self.assertIsNotNone(stored.retain_until)

    def test_object_key_rejects_path_traversal(self) -> None:
        with self.assertRaises(ValidationError):
            self._pending_file(object_key="../escape.pdf")

    def test_ready_status_requires_checksum_and_clean_scan(self) -> None:
        with self.assertRaises(ValidationError):
            self._pending_file(
                status=StoredFile.Status.READY,
                scan_status=StoredFile.ScanStatus.CLEAN,
                checksum="",
            )
        with self.assertRaises(ValidationError):
            self._ready_file(scan_status=StoredFile.ScanStatus.PENDING)

    def test_attachment_links_ready_file_to_record_field(self) -> None:
        stored = self._ready_file()
        link = RecordAttachment.objects.create(
            organization=self.organization,
            record=self.record,
            field=self.attachment_field,
            file=stored,
            created_by=self.owner,
        )
        link.refresh_from_db()
        self.assertEqual(link.record_id, self.record.id)
        self.assertEqual(link.field_id, self.attachment_field.id)
        self.assertEqual(link.file_id, stored.id)

    def test_pending_file_cannot_attach(self) -> None:
        stored = self._pending_file()
        with self.assertRaises(ValidationError):
            RecordAttachment.objects.create(
                organization=self.organization,
                record=self.record,
                field=self.attachment_field,
                file=stored,
                created_by=self.owner,
            )

    def test_non_attachment_field_cannot_link_a_file(self) -> None:
        stored = self._ready_file()
        with self.assertRaises(ValidationError):
            RecordAttachment.objects.create(
                organization=self.organization,
                record=self.record,
                field=self.title_field,
                file=stored,
                created_by=self.owner,
            )

    def test_attachment_rejects_a_file_from_another_tenant(self) -> None:
        other_owner = _activate_user("file-other-owner@example.com")
        other_org = provision_organization(
            actor=other_owner,
            name="Other File Org",
            slug="other-file-org",
        )
        bind_tenant(other_org)
        foreign = StoredFile.objects.create(
            organization=other_org,
            uploaded_by=other_owner,
            object_key=f"org/{other_org.id}/files/{uuid4()}",
            original_filename="foreign.pdf",
            checksum="sha256:foreign",
            status=StoredFile.Status.READY,
            scan_status=StoredFile.ScanStatus.CLEAN,
            size_bytes=8,
        )
        bind_tenant(self.organization)
        with self.assertRaises(ValidationError):
            RecordAttachment.objects.create(
                organization=self.organization,
                record=self.record,
                field=self.attachment_field,
                file=foreign,
                created_by=self.owner,
            )

    def test_duplicate_attachment_is_rejected(self) -> None:
        stored = self._ready_file()
        RecordAttachment.objects.create(
            organization=self.organization,
            record=self.record,
            field=self.attachment_field,
            file=stored,
            created_by=self.owner,
        )
        with self.assertRaises(ValidationError):
            RecordAttachment.objects.create(
                organization=self.organization,
                record=self.record,
                field=self.attachment_field,
                file=stored,
                created_by=self.owner,
            )

    def test_deleted_record_cannot_receive_attachment(self) -> None:
        stored = self._ready_file()
        self.record.deleted_at = timezone.now()
        self.record.save(update_fields=["deleted_at", "updated_at"])
        with self.assertRaises(ValidationError):
            RecordAttachment.objects.create(
                organization=self.organization,
                record=self.record,
                field=self.attachment_field,
                file=stored,
                created_by=self.owner,
            )

    def test_image_field_rejects_pdf_file(self) -> None:
        image_field = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="photos",
            label="Photos",
            field_type=EntityField.FieldType.ATTACHMENT,
            configuration={"kind": "image"},
        )
        stored = self._ready_file()
        with self.assertRaises(ValidationError):
            RecordAttachment.objects.create(
                organization=self.organization,
                record=self.record,
                field=image_field,
                file=stored,
                created_by=self.owner,
            )


class FileTenantIsolationTests(TransactionTestCase):
    def setUp(self) -> None:
        self.owner_a = _activate_user("file-owner-a@example.com")
        self.owner_b = _activate_user("file-owner-b@example.com")
        self.org_a = provision_organization(
            actor=self.owner_a, name="File Org A", slug="file-org-a"
        )
        self.org_b = provision_organization(
            actor=self.owner_b, name="File Org B", slug="file-org-b"
        )
        self.file_a = self._seed_ready_file(self.org_a, self.owner_a, "file-a")
        self.file_b = self._seed_ready_file(self.org_b, self.owner_b, "file-b")
        grant_runtime_on_current_database()

    def _seed_ready_file(self, organization, owner: User, suffix: str) -> StoredFile:
        with transaction.atomic():
            bind_tenant(organization)
            workspace = Workspace.objects.get(organization=organization, is_default=True)
            application = Application.objects.create(
                organization=organization,
                workspace=workspace,
                name="Requests",
                slug=f"requests-{suffix}",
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
                checksum=f"sha256:{suffix}",
                published_by=owner,
                published_at=timezone.now(),
            )
            field = EntityField.objects.create(
                organization=organization,
                entity=entity,
                alias="documents",
                label="Documents",
                field_type=EntityField.FieldType.ATTACHMENT,
                configuration={},
            )
            record = EntityRecord.objects.create(
                organization=organization,
                entity=entity,
                schema_version=schema_version,
                data={},
                created_by=owner,
                updated_by=owner,
            )
            stored = StoredFile.objects.create(
                organization=organization,
                uploaded_by=owner,
                object_key=f"org/{organization.id}/files/{uuid4()}",
                original_filename=f"{suffix}.pdf",
                content_type="application/pdf",
                size_bytes=16,
                checksum=f"sha256:{suffix}",
                status=StoredFile.Status.READY,
                scan_status=StoredFile.ScanStatus.CLEAN,
            )
            RecordAttachment.objects.create(
                organization=organization,
                record=record,
                field=field,
                file=stored,
                created_by=owner,
            )
            return stored

    def test_runtime_role_hides_foreign_files_and_attachments(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT count(*) FROM files_storedfile")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                cursor.execute("SELECT DISTINCT organization_id FROM files_storedfile")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {self.org_a.id})
                cursor.execute("SELECT DISTINCT organization_id FROM files_recordattachment")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {self.org_a.id})
                cursor.execute(
                    "SELECT id FROM files_storedfile WHERE organization_id = %s",
                    [str(self.org_b.id)],
                )
                self.assertEqual(cursor.fetchall(), [])
                cursor.execute(
                    "SELECT id FROM files_storedfile WHERE id = %s",
                    [str(self.file_b.id)],
                )
                self.assertEqual(cursor.fetchall(), [])
                conn.rollback()

    def test_runtime_role_rejects_foreign_file_writes(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                with self.assertRaises(psycopg.Error):
                    cursor.execute(
                        """
                        INSERT INTO files_storedfile (
                            id, organization_id, object_key, original_filename, content_type,
                            classification, size_bytes, checksum, status, scan_status,
                            created_at, updated_at
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW(), NOW())
                        """,
                        [
                            str(uuid4()),
                            str(self.org_b.id),
                            f"org/{self.org_b.id}/files/{uuid4()}",
                            "foreign.pdf",
                            "application/pdf",
                            "standard",
                            8,
                            "sha256:foreign",
                            "pending",
                            "pending",
                        ],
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
                [["files_recordattachment", "files_storedfile"]],
            )
            rows = cursor.fetchall()
        self.assertEqual(len(rows), 2)
        for _name, enabled, forced, owner in rows:
            self.assertTrue(enabled)
            self.assertTrue(forced)
            self.assertNotEqual(owner, RUNTIME_ROLE)

    def test_guessed_foreign_file_id_is_hidden(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                cursor.execute("SELECT id FROM files_storedfile WHERE id = %s", [str(uuid4())])
                self.assertEqual(cursor.fetchall(), [])
                conn.rollback()


class FileConstraintTests(TestCase):
    def test_file_tables_expose_composite_organization_id_keys(self) -> None:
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
                [["files_storedfile", "files_recordattachment"]],
            )
            names = {row[0] for row in cursor.fetchall()}
        self.assertIn("files_storedfile_org_id_uniq", names)
        self.assertIn("files_attachment_org_id_uniq", names)

    def test_ready_status_check_rejects_unclean_scan_at_the_database(self) -> None:
        owner = _activate_user("file-constraint-owner@example.com")
        organization = provision_organization(
            actor=owner, name="File Constraint Org", slug="file-constraint-org"
        )
        bind_tenant(organization)
        stored = StoredFile.objects.create(
            organization=organization,
            uploaded_by=owner,
            object_key=f"org/{organization.id}/files/{uuid4()}",
            original_filename="ready.pdf",
            checksum="sha256:ready",
            status=StoredFile.Status.READY,
            scan_status=StoredFile.ScanStatus.CLEAN,
            size_bytes=4,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                StoredFile.objects.filter(pk=stored.pk).update(
                    scan_status=StoredFile.ScanStatus.PENDING
                )

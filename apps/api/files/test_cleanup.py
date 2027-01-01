from datetime import timedelta
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from files.cleanup import cleanup_organization_files, organization_file_quota_usage
from files.models import RecordAttachment, StoredFile
from files.object_storage import head_object, require_object_storage_settings, s3_client
from files.test_download_api import PDF_BYTES, _put_bytes
from identity.models import User
from records.models import EntityRecord
from tenancy.models import Membership, Workspace
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant


def _csrf_client() -> APIClient:
    client = APIClient(enforce_csrf_checks=True)
    response = client.get("/api/v1/auth/csrf")
    client.credentials(HTTP_X_CSRFTOKEN=response.json()["csrfToken"])
    return client


def _activate_user(email: str, password: str) -> User:
    user = User.objects.create_user(email, password)
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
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


def _token_from_outbox() -> str:
    body = mail.outbox[-1].body
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    return lines[2]


class FileCleanupTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("cleanup-owner@example.com", self.password)
        self.employee = _activate_user("cleanup-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Cleanup Org",
            slug="cleanup-org",
        )
        bind_tenant(self.organization)
        invitation = issue_invitation(
            actor=self.owner,
            organization=self.organization,
            email=self.employee.email,
            role=Membership.Role.MEMBER,
        )
        accept_invitation(
            actor=self.employee,
            invitation_id=invitation.id,
            raw_token=_token_from_outbox(),
        )
        bind_tenant(self.organization)
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)

    def _initiate(self) -> dict:
        response = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/files/uploads",
            {
                "filename": "invoice.pdf",
                "contentType": "application/pdf",
                "sizeBytes": len(PDF_BYTES),
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def test_expired_pending_upload_is_deleted_and_quota_is_released(self) -> None:
        initiated = self._initiate()
        _put_bytes(initiated["uploadUrl"], initiated["uploadHeaders"], PDF_BYTES)
        bind_tenant(self.organization)
        stored = StoredFile.objects.get(pk=initiated["fileId"])
        stored.retain_until = timezone.now() - timedelta(seconds=1)
        stored.save(update_fields=["retain_until", "updated_at"])
        self.assertEqual(organization_file_quota_usage(organization=self.organization), 1)
        result = cleanup_organization_files(organization=self.organization)
        self.assertEqual(result.deleted_files, 1)
        bind_tenant(self.organization)
        stored.refresh_from_db()
        self.assertEqual(stored.status, StoredFile.Status.DELETED)
        self.assertIsNone(head_object(stored.object_key))
        self.assertEqual(organization_file_quota_usage(organization=self.organization), 0)

    def test_attached_ready_file_is_retained(self) -> None:
        initiated = self._initiate()
        _put_bytes(initiated["uploadUrl"], initiated["uploadHeaders"], PDF_BYTES)
        finalized = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/files/{initiated['fileId']}/finalize",
            {},
            format="json",
        )
        self.assertEqual(finalized.status_code, 200, finalized.content)
        bind_tenant(self.organization)
        stored = StoredFile.objects.get(pk=initiated["fileId"])
        stored.retain_until = timezone.now() - timedelta(seconds=1)
        stored.save(update_fields=["retain_until", "updated_at"])
        workspace = Workspace.objects.get(organization=self.organization, is_default=True)
        application = Application.objects.create(
            organization=self.organization,
            workspace=workspace,
            name="Requests",
            slug="requests",
        )
        entity = Entity.objects.create(
            organization=self.organization,
            application=application,
            name="Request",
            alias="request",
        )
        field = EntityField.objects.create(
            organization=self.organization,
            entity=entity,
            alias="documents",
            label="Documents",
            field_type=EntityField.FieldType.ATTACHMENT,
            configuration={},
        )
        schema = EntityVersion.objects.create(
            organization=self.organization,
            entity=entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:cleanup-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        record = EntityRecord.objects.create(
            organization=self.organization,
            entity=entity,
            schema_version=schema,
            data={},
            created_by=self.employee,
            updated_by=self.employee,
        )
        RecordAttachment.objects.create(
            organization=self.organization,
            record=record,
            field=field,
            file=stored,
            created_by=self.employee,
        )
        result = cleanup_organization_files(organization=self.organization)
        self.assertEqual(result.deleted_files, 0)
        self.assertEqual(result.retained_attached, 1)
        bind_tenant(self.organization)
        stored.refresh_from_db()
        self.assertEqual(stored.status, StoredFile.Status.READY)
        self.assertIsNotNone(head_object(stored.object_key))

    def test_orphan_object_is_deleted_without_touching_another_tenant(self) -> None:
        other_owner = _activate_user("cleanup-other@example.com", self.password)
        other = provision_organization(
            actor=other_owner,
            name="Cleanup Other",
            slug="cleanup-other",
        )
        bind_tenant(self.organization)
        orphan_key = f"org/{self.organization.id}/files/{uuid4()}"
        foreign_key = f"org/{other.id}/files/{uuid4()}"
        config = require_object_storage_settings()
        client = s3_client()
        client.put_object(
            Bucket=config["bucket"],
            Key=orphan_key,
            Body=PDF_BYTES,
            ContentType="application/pdf",
        )
        bind_tenant(other)
        client.put_object(
            Bucket=config["bucket"],
            Key=foreign_key,
            Body=PDF_BYTES,
            ContentType="application/pdf",
        )
        result = cleanup_organization_files(organization=self.organization)
        self.assertGreaterEqual(result.deleted_objects, 1)
        self.assertIsNone(head_object(orphan_key))
        self.assertIsNotNone(head_object(foreign_key))

    @override_settings(MAX_FILES_PER_ORGANIZATION=1)
    def test_quota_counts_only_non_deleted_files(self) -> None:
        first = self._initiate()
        blocked = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/files/uploads",
            {
                "filename": "receipt.pdf",
                "contentType": "application/pdf",
                "sizeBytes": len(PDF_BYTES),
            },
            format="json",
        )
        self.assertEqual(blocked.status_code, 409, blocked.content)
        bind_tenant(self.organization)
        stored = StoredFile.objects.get(pk=first["fileId"])
        stored.retain_until = timezone.now() - timedelta(seconds=1)
        stored.save(update_fields=["retain_until", "updated_at"])
        cleanup_organization_files(organization=self.organization)
        retried = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/files/uploads",
            {
                "filename": "receipt.pdf",
                "contentType": "application/pdf",
                "sizeBytes": len(PDF_BYTES),
            },
            format="json",
        )
        self.assertEqual(retried.status_code, 201, retried.content)

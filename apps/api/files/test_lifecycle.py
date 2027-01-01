import time
from datetime import timedelta
from urllib.error import HTTPError
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from files.cleanup import cleanup_organization_files
from files.models import StoredFile
from files.object_storage import assert_anonymous_access_denied, head_object
from files.scanner import EICAR_SIGNATURE
from files.test_download_api import PDF_BYTES, _get_bytes, _put_bytes
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from tenancy.models import Membership, Workspace
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant

EICAR_PDF = b"%PDF-1.4\n" + EICAR_SIGNATURE + b"\n%%EOF\n"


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


class FileLifecycleTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner_a = _activate_user("lifecycle-owner-a@example.com", self.password)
        self.employee_a = _activate_user("lifecycle-emp-a@example.com", self.password)
        self.owner_b = _activate_user("lifecycle-owner-b@example.com", self.password)
        self.employee_b = _activate_user("lifecycle-emp-b@example.com", self.password)
        self.org_a = provision_organization(
            actor=self.owner_a, name="Lifecycle Org A", slug="lifecycle-org-a"
        )
        self.org_b = provision_organization(
            actor=self.owner_b, name="Lifecycle Org B", slug="lifecycle-org-b"
        )
        self.client_a = self._member_client(self.org_a, self.owner_a, self.employee_a)
        self.client_b = self._member_client(self.org_b, self.owner_b, self.employee_b)
        self.record_a, self.field_a = self._published_attachment_record(
            self.org_a, self.owner_a, self.employee_a, self.client_a
        )
        self.record_b, self.field_b = self._published_attachment_record(
            self.org_b, self.owner_b, self.employee_b, self.client_b
        )

    def _member_client(self, organization, owner, employee) -> APIClient:
        bind_tenant(organization)
        invitation = issue_invitation(
            actor=owner,
            organization=organization,
            email=employee.email,
            role=Membership.Role.MEMBER,
        )
        accept_invitation(
            actor=employee,
            invitation_id=invitation.id,
            raw_token=_token_from_outbox(),
        )
        bind_tenant(organization)
        client = _csrf_client()
        _login(client, employee.email, self.password)
        return client

    def _published_attachment_record(self, organization, owner, employee, client):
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
        title = EntityField.objects.create(
            organization=organization,
            entity=entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            required=True,
        )
        documents = EntityField.objects.create(
            organization=organization,
            entity=entity,
            alias="documents",
            label="Documents",
            field_type=EntityField.FieldType.ATTACHMENT,
            configuration={},
        )
        seed_default_field_permissions(organization=organization, field=title)
        seed_default_field_permissions(organization=organization, field=documents)
        schema = EntityVersion.objects.create(
            organization=organization,
            entity=entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:lifecycle-1",
            published_by=owner,
            published_at=timezone.now(),
        )
        created = client.post(
            f"/api/v1/organizations/{organization.id}/entities/{entity.id}/records",
            {"schemaVersionId": str(schema.id), "data": {str(title.id): "Paper"}},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(created.status_code, 201, created.content)
        return created.json()["record"], documents

    def _ready_file(self, client, organization, payload: bytes = PDF_BYTES) -> str:
        initiated = client.post(
            f"/api/v1/organizations/{organization.id}/files/uploads",
            {
                "filename": "invoice.pdf",
                "contentType": "application/pdf",
                "sizeBytes": len(payload),
            },
            format="json",
        )
        self.assertEqual(initiated.status_code, 201, initiated.content)
        body = initiated.json()
        _put_bytes(body["uploadUrl"], body["uploadHeaders"], payload)
        finalized = client.post(
            f"/api/v1/organizations/{organization.id}/files/{body['fileId']}/finalize",
            {},
            format="json",
        )
        self.assertEqual(finalized.status_code, 200, finalized.content)
        return body["fileId"]

    def test_lifecycle_denies_foreign_forged_oversize_malicious_and_failed_scans(self) -> None:
        file_id = self._ready_file(self.client_a, self.org_a)
        linked = self.client_a.post(
            f"/api/v1/organizations/{self.org_a.id}/records/{self.record_a['id']}/attachments",
            {
                "fieldId": str(self.field_a.id),
                "fileId": file_id,
                "expectedRecordVersion": 1,
            },
            format="json",
        )
        self.assertEqual(linked.status_code, 201, linked.content)
        file_b = self._ready_file(self.client_b, self.org_b)
        linked_b = self.client_b.post(
            f"/api/v1/organizations/{self.org_b.id}/records/{self.record_b['id']}/attachments",
            {
                "fieldId": str(self.field_b.id),
                "fileId": file_b,
                "expectedRecordVersion": 1,
            },
            format="json",
        )
        self.assertEqual(linked_b.status_code, 201, linked_b.content)
        bind_tenant(self.org_a)
        stored = StoredFile.objects.get(pk=file_id)
        assert_anonymous_access_denied(stored.object_key)
        foreign_meta = self.client_a.get(f"/api/v1/organizations/{self.org_b.id}/files/{file_b}")
        foreign_download = self.client_a.post(
            f"/api/v1/organizations/{self.org_b.id}/files/{file_b}/download",
            {},
            format="json",
        )
        guessed = self.client_a.get(f"/api/v1/organizations/{self.org_a.id}/files/{uuid4()}")
        foreign_in_tenant = self.client_a.get(
            f"/api/v1/organizations/{self.org_a.id}/files/{file_b}"
        )
        self.assertEqual(foreign_meta.status_code, 404, foreign_meta.content)
        self.assertEqual(foreign_download.status_code, 404, foreign_download.content)
        self.assertEqual(guessed.status_code, 404, guessed.content)
        self.assertEqual(foreign_in_tenant.status_code, 404, foreign_in_tenant.content)
        bind_tenant(self.org_a)
        file_count_before = StoredFile.objects.count()
        oversize = self.client_a.post(
            f"/api/v1/organizations/{self.org_a.id}/files/uploads",
            {
                "filename": "invoice.pdf",
                "contentType": "application/pdf",
                "sizeBytes": 10_485_761,
            },
            format="json",
        )
        self.assertEqual(oversize.status_code, 400, oversize.content)
        bind_tenant(self.org_a)
        self.assertEqual(StoredFile.objects.count(), file_count_before)
        infected_id = self._ready_file(self.client_a, self.org_a, payload=EICAR_PDF)
        bind_tenant(self.org_a)
        infected = StoredFile.objects.get(pk=infected_id)
        self.assertEqual(infected.status, StoredFile.Status.REJECTED)
        infected_download = self.client_a.post(
            f"/api/v1/organizations/{self.org_a.id}/files/{infected_id}/download",
            {},
            format="json",
        )
        self.assertEqual(infected_download.status_code, 400, infected_download.content)
        with override_settings(MALWARE_SCANNER="missing-engine"):
            failed_id = self._ready_file(self.client_a, self.org_a)
        bind_tenant(self.org_a)
        failed = StoredFile.objects.get(pk=failed_id)
        self.assertEqual(failed.status, StoredFile.Status.QUARANTINED)
        failed_download = self.client_a.post(
            f"/api/v1/organizations/{self.org_a.id}/files/{failed_id}/download",
            {},
            format="json",
        )
        self.assertEqual(failed_download.status_code, 400, failed_download.content)
        with override_settings(DOWNLOAD_URL_TTL_SECONDS=1):
            authorized = self.client_a.post(
                f"/api/v1/organizations/{self.org_a.id}/files/{file_id}/download",
                {},
                format="json",
            )
            self.assertEqual(authorized.status_code, 200, authorized.content)
            time.sleep(2)
            with self.assertRaises(HTTPError) as expired:
                _get_bytes(authorized.json()["downloadUrl"])
            self.assertIn(expired.exception.code, {401, 403})
            expired.exception.close()
        bind_tenant(self.org_a)
        infected.retain_until = timezone.now() - timedelta(seconds=1)
        infected.save(update_fields=["retain_until", "updated_at"])
        cleanup_organization_files(organization=self.org_a)
        bind_tenant(self.org_a)
        infected.refresh_from_db()
        self.assertEqual(infected.status, StoredFile.Status.DELETED)
        self.assertIsNone(head_object(infected.object_key))
        stored.refresh_from_db()
        self.assertEqual(stored.status, StoredFile.Status.READY)

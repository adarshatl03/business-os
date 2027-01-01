import time
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from audit.models import AuditEvent
from entities.models import Entity, EntityField, EntityVersion
from files.models import StoredFile
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from tenancy.models import Membership, Workspace
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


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


def _put_bytes(upload_url: str, headers: dict[str, str], payload: bytes) -> None:
    request = Request(upload_url, data=payload, method="PUT", headers=headers)
    with urlopen(request, timeout=5) as uploaded:
        if uploaded.status not in {200, 201, 204}:
            raise AssertionError(uploaded.status)


def _get_bytes(download_url: str) -> tuple[bytes, str]:
    with urlopen(download_url, timeout=5) as downloaded:
        return downloaded.read(), downloaded.headers.get("Content-Disposition", "")


class FileDownloadApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("download-api-owner@example.com", self.password)
        self.employee = _activate_user("download-api-employee@example.com", self.password)
        self.other_employee = _activate_user("download-api-other-emp@example.com", self.password)
        self.auditor = _activate_user("download-api-auditor@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Download API Org",
            slug="download-api-org",
        )
        bind_tenant(self.organization)
        memberships = {}
        for user in (self.employee, self.other_employee, self.auditor):
            invitation = issue_invitation(
                actor=self.owner,
                organization=self.organization,
                email=user.email,
                role=Membership.Role.MEMBER,
            )
            memberships[user.email] = accept_invitation(
                actor=user,
                invitation_id=invitation.id,
                raw_token=_token_from_outbox(),
            )
            bind_tenant(self.organization)
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        assigned = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{memberships[self.auditor.email].id}/roles",
            {"roleKey": "auditor"},
            format="json",
        )
        self.assertEqual(assigned.status_code, 200, assigned.content)
        revoked = self.owner_client.delete(
            f"/api/v1/organizations/{self.organization.id}/members/"
            f"{memberships[self.auditor.email].id}/roles/employee",
            format="json",
        )
        self.assertEqual(revoked.status_code, 200, revoked.content)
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
        self.title = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            required=True,
        )
        self.documents = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="documents",
            label="Documents",
            field_type=EntityField.FieldType.ATTACHMENT,
            configuration={},
        )
        for field in (self.title, self.documents):
            seed_default_field_permissions(organization=self.organization, field=field)
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:download-api-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.other_employee_client = _csrf_client()
        _login(self.other_employee_client, self.other_employee.email, self.password)
        self.auditor_client = _csrf_client()
        _login(self.auditor_client, self.auditor.email, self.password)
        self.other_owner = _activate_user("download-api-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Download API Other",
            slug="download-api-other",
        )
        bind_tenant(self.organization)

    def _ready_file(self, client: APIClient | None = None) -> str:
        actor = client or self.employee_client
        initiated = actor.post(
            f"/api/v1/organizations/{self.organization.id}/files/uploads",
            {
                "filename": "invoice.pdf",
                "contentType": "application/pdf",
                "sizeBytes": len(PDF_BYTES),
            },
            format="json",
        )
        self.assertEqual(initiated.status_code, 201, initiated.content)
        body = initiated.json()
        _put_bytes(body["uploadUrl"], body["uploadHeaders"], PDF_BYTES)
        finalized = actor.post(
            f"/api/v1/organizations/{self.organization.id}/files/{body['fileId']}/finalize",
            {},
            format="json",
        )
        self.assertEqual(finalized.status_code, 200, finalized.content)
        return body["fileId"]

    def _create_record(self) -> dict:
        response = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/entities/{self.entity.id}/records",
            {"schemaVersionId": str(self.schema_version.id), "data": {str(self.title.id): "Paper"}},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()["record"]

    def _file_url(self, file_id: str, organization_id=None) -> str:
        return f"/api/v1/organizations/{organization_id or self.organization.id}/files/{file_id}"

    def test_uploader_and_authorized_reader_can_download_ready_file(self) -> None:
        record = self._create_record()
        file_id = self._ready_file()
        metadata = self.employee_client.get(self._file_url(file_id))
        self.assertEqual(metadata.status_code, 200, metadata.content)
        self.assertEqual(metadata.json()["filename"], "invoice.pdf")
        self.assertNotIn("objectKey", metadata.json())
        linked = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/records/{record['id']}/attachments",
            {
                "fieldId": str(self.documents.id),
                "fileId": file_id,
                "expectedRecordVersion": 1,
            },
            format="json",
        )
        self.assertEqual(linked.status_code, 201, linked.content)
        authorized = self.employee_client.post(
            f"{self._file_url(file_id)}/download",
            {},
            format="json",
        )
        self.assertEqual(authorized.status_code, 200, authorized.content)
        payload = authorized.json()
        self.assertIn("downloadUrl", payload)
        self.assertIn("expiresAt", payload)
        body, disposition = _get_bytes(payload["downloadUrl"])
        self.assertEqual(body, PDF_BYTES)
        self.assertIn("attachment", disposition)
        self.assertIn("invoice.pdf", disposition)
        self.assertNotIn("inline", disposition)
        self.assertTrue(payload["downloadUrl"].startswith(payload["downloadOrigin"]))
        self.assertNotIn("/api/v1/", payload["downloadUrl"])
        with urlopen(payload["downloadUrl"], timeout=5) as downloaded:
            content_type = downloaded.headers.get("Content-Type", "")
            self.assertTrue(content_type.startswith("application/pdf"))
        auditor = self.auditor_client.post(
            f"{self._file_url(file_id)}/download",
            {},
            format="json",
        )
        self.assertEqual(auditor.status_code, 200, auditor.content)
        auditor_meta = self.auditor_client.get(self._file_url(file_id))
        self.assertEqual(auditor_meta.status_code, 200, auditor_meta.content)
        bind_tenant(self.organization)
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="file.download.authorize",
                target_id=file_id,
            ).exists()
        )

    def test_pending_foreign_and_unattached_files_are_hidden_or_rejected(self) -> None:
        pending = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/files/uploads",
            {
                "filename": "invoice.pdf",
                "contentType": "application/pdf",
                "sizeBytes": len(PDF_BYTES),
            },
            format="json",
        )
        self.assertEqual(pending.status_code, 201, pending.content)
        pending_id = pending.json()["fileId"]
        pending_meta = self.employee_client.get(self._file_url(pending_id))
        self.assertEqual(pending_meta.status_code, 200, pending_meta.content)
        pending_download = self.employee_client.post(
            f"{self._file_url(pending_id)}/download",
            {},
            format="json",
        )
        self.assertEqual(pending_download.status_code, 400, pending_download.content)
        file_id = self._ready_file()
        other_meta = self.other_employee_client.get(self._file_url(file_id))
        other_download = self.other_employee_client.post(
            f"{self._file_url(file_id)}/download",
            {},
            format="json",
        )
        self.assertEqual(other_meta.status_code, 404, other_meta.content)
        self.assertEqual(other_download.status_code, 404, other_download.content)
        missing = self.employee_client.get(self._file_url(str(uuid4())))
        self.assertEqual(missing.status_code, 404, missing.content)
        foreign_org = self.employee_client.get(
            self._file_url(file_id, organization_id=self.other_org.id)
        )
        self.assertEqual(foreign_org.status_code, 404, foreign_org.content)

    def test_owner_csrf_scope_and_expiry_are_enforced(self) -> None:
        record = self._create_record()
        file_id = self._ready_file()
        linked = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/records/{record['id']}/attachments",
            {
                "fieldId": str(self.documents.id),
                "fileId": file_id,
                "expectedRecordVersion": 1,
            },
            format="json",
        )
        self.assertEqual(linked.status_code, 201, linked.content)
        owner = self.owner_client.get(self._file_url(file_id))
        self.assertEqual(owner.status_code, 403, owner.content)
        other_scope = self.other_employee_client.post(
            f"{self._file_url(file_id)}/download",
            {},
            format="json",
        )
        self.assertEqual(other_scope.status_code, 404, other_scope.content)
        csrf_client = _csrf_client()
        _login(csrf_client, self.employee.email, self.password)
        csrf_client.credentials()
        missing_csrf = csrf_client.post(
            f"{self._file_url(file_id)}/download",
            {},
            format="json",
        )
        self.assertEqual(missing_csrf.status_code, 403, missing_csrf.content)
        with override_settings(DOWNLOAD_URL_TTL_SECONDS=1):
            authorized = self.employee_client.post(
                f"{self._file_url(file_id)}/download",
                {},
                format="json",
            )
            self.assertEqual(authorized.status_code, 200, authorized.content)
            time.sleep(2)
            with self.assertRaises(HTTPError) as expired:
                _get_bytes(authorized.json()["downloadUrl"])
            self.assertIn(expired.exception.code, {401, 403})
            expired.exception.close()
        unlinked = self.employee_client.delete(
            f"/api/v1/organizations/{self.organization.id}/records/{record['id']}/attachments/"
            f"{linked.json()['attachment']['id']}",
            {"expectedRecordVersion": 2},
            format="json",
        )
        self.assertEqual(unlinked.status_code, 200, unlinked.content)
        auditor_after = self.auditor_client.get(self._file_url(file_id))
        self.assertEqual(auditor_after.status_code, 404, auditor_after.content)
        uploader_after = self.employee_client.get(self._file_url(file_id))
        self.assertEqual(uploader_after.status_code, 200, uploader_after.content)
        bind_tenant(self.organization)
        stored = StoredFile.objects.get(pk=file_id)
        self.assertEqual(stored.status, StoredFile.Status.READY)

    def test_image_download_uses_safe_type_and_attachment_disposition(self) -> None:
        png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24
        initiated = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/files/uploads",
            {
                "filename": "photo.png",
                "contentType": "image/png",
                "sizeBytes": len(png),
            },
            format="json",
        )
        self.assertEqual(initiated.status_code, 201, initiated.content)
        body = initiated.json()
        _put_bytes(body["uploadUrl"], body["uploadHeaders"], png)
        finalized = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/files/{body['fileId']}/finalize",
            {},
            format="json",
        )
        self.assertEqual(finalized.status_code, 200, finalized.content)
        authorized = self.employee_client.post(
            f"{self._file_url(body['fileId'])}/download",
            {},
            format="json",
        )
        self.assertEqual(authorized.status_code, 200, authorized.content)
        with urlopen(authorized.json()["downloadUrl"], timeout=5) as downloaded:
            content_type = downloaded.headers.get("Content-Type", "")
            disposition = downloaded.headers.get("Content-Disposition", "")
        self.assertTrue(content_type.startswith("image/png"))
        self.assertIn("attachment", disposition)
        self.assertNotIn("text/html", content_type)
        self.assertNotIn("inline", disposition)

from urllib.request import Request, urlopen
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from audit.models import AuditEvent
from entities.models import Entity, EntityField, EntityVersion
from files.models import RecordAttachment, StoredFile
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import FieldPermission, PermissionPolicy, Role
from records.models import EntityRecord
from tenancy.models import Membership, Workspace
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 24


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


class RecordAttachmentApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("attach-api-owner@example.com", self.password)
        self.employee = _activate_user("attach-api-employee@example.com", self.password)
        self.other_employee = _activate_user("attach-api-other-emp@example.com", self.password)
        self.auditor = _activate_user("attach-api-auditor@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Attach API Org",
            slug="attach-api-org",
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
            configuration={"maxFiles": 1, "maxFileBytes": 64},
        )
        self.photos = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="photos",
            label="Photos",
            field_type=EntityField.FieldType.ATTACHMENT,
            configuration={"kind": "image", "maxFiles": 2},
        )
        for field in (self.title, self.documents, self.photos):
            seed_default_field_permissions(organization=self.organization, field=field)
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:attach-api-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        PermissionPolicy.objects.create(
            organization=self.organization,
            role=employee_role,
            scope_type=PermissionPolicy.ScopeType.ORGANIZATION,
            action="record.delete",
            effect=PermissionPolicy.Effect.ALLOW,
            predicate={"record_scope": "own"},
        )
        self.organization.policy_revision += 1
        self.organization.save(update_fields=["policy_revision", "updated_at"])
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.other_employee_client = _csrf_client()
        _login(self.other_employee_client, self.other_employee.email, self.password)
        self.auditor_client = _csrf_client()
        _login(self.auditor_client, self.auditor.email, self.password)
        self.other_owner = _activate_user("attach-api-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Attach API Other",
            slug="attach-api-other",
        )
        bind_tenant(self.organization)

    def _collection_url(self) -> str:
        return f"/api/v1/organizations/{self.organization.id}/entities/{self.entity.id}/records"

    def _attachments_url(self, record_id: str, organization_id=None) -> str:
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}/records/"
            f"{record_id}/attachments"
        )

    def _unlink_url(self, record_id: str, attachment_id: str) -> str:
        return f"{self._attachments_url(record_id)}/{attachment_id}"

    def _create_record(self, client: APIClient | None = None) -> dict:
        response = (client or self.employee_client).post(
            self._collection_url(),
            {"schemaVersionId": str(self.schema_version.id), "data": {str(self.title.id): "Paper"}},
            format="json",
            HTTP_IDEMPOTENCY_KEY=str(uuid4()),
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()["record"]

    def _ready_file(
        self,
        client: APIClient | None = None,
        *,
        filename: str = "invoice.pdf",
        content_type: str = "application/pdf",
        payload: bytes = PDF_BYTES,
    ) -> str:
        actor = client or self.employee_client
        initiated = actor.post(
            f"/api/v1/organizations/{self.organization.id}/files/uploads",
            {
                "filename": filename,
                "contentType": content_type,
                "sizeBytes": len(payload),
            },
            format="json",
        )
        self.assertEqual(initiated.status_code, 201, initiated.content)
        body = initiated.json()
        _put_bytes(body["uploadUrl"], body["uploadHeaders"], payload)
        finalized = actor.post(
            f"/api/v1/organizations/{self.organization.id}/files/{body['fileId']}/finalize",
            {},
            format="json",
        )
        self.assertEqual(finalized.status_code, 200, finalized.content)
        self.assertEqual(finalized.json()["status"], StoredFile.Status.READY)
        return body["fileId"]

    def test_employee_can_link_list_and_unlink_ready_file(self) -> None:
        record = self._create_record()
        file_id = self._ready_file()
        linked = self.employee_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.documents.id),
                "fileId": file_id,
                "expectedRecordVersion": 1,
            },
            format="json",
        )
        self.assertEqual(linked.status_code, 201, linked.content)
        attachment = linked.json()["attachment"]
        self.assertEqual(attachment["fileId"], file_id)
        self.assertEqual(attachment["fieldId"], str(self.documents.id))
        self.assertEqual(attachment["filename"], "invoice.pdf")
        self.assertNotIn("downloadUrl", attachment)
        self.assertEqual(linked.json()["recordVersion"], 2)
        self.assertEqual(linked["ETag"], '"record-2"')
        listed = self.employee_client.get(self._attachments_url(record["id"]))
        self.assertEqual(listed.status_code, 200, listed.content)
        self.assertEqual([item["id"] for item in listed.json()["items"]], [attachment["id"]])
        bind_tenant(self.organization)
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="record.attachment.link",
                target_id=attachment["id"],
            ).exists()
        )
        unlinked = self.employee_client.delete(
            self._unlink_url(record["id"], attachment["id"]),
            {"expectedRecordVersion": 2},
            format="json",
        )
        self.assertEqual(unlinked.status_code, 200, unlinked.content)
        self.assertEqual(unlinked.json()["recordVersion"], 3)
        empty = self.employee_client.get(self._attachments_url(record["id"]))
        self.assertEqual(empty.json()["items"], [])
        bind_tenant(self.organization)
        stored = StoredFile.objects.get(pk=file_id)
        self.assertEqual(stored.status, StoredFile.Status.READY)
        self.assertFalse(RecordAttachment.objects.filter(pk=attachment["id"]).exists())
        self.assertTrue(
            AuditEvent.objects.filter(
                organization=self.organization,
                event="record.attachment.unlink",
                target_id=attachment["id"],
            ).exists()
        )

    def test_type_size_count_and_duplicate_limits_are_enforced(self) -> None:
        record = self._create_record()
        pdf_id = self._ready_file()
        png_id = self._ready_file(
            filename="photo.png",
            content_type="image/png",
            payload=PNG_BYTES,
        )
        image_pdf = self.employee_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.photos.id),
                "fileId": pdf_id,
                "expectedRecordVersion": 1,
            },
            format="json",
        )
        self.assertEqual(image_pdf.status_code, 400, image_pdf.content)
        oversized = self._ready_file(payload=PDF_BYTES + b"0123456789abcdef012345")
        too_big = self.employee_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.documents.id),
                "fileId": oversized,
                "expectedRecordVersion": 1,
            },
            format="json",
        )
        self.assertEqual(too_big.status_code, 400, too_big.content)
        linked = self.employee_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.documents.id),
                "fileId": pdf_id,
                "expectedRecordVersion": 1,
            },
            format="json",
        )
        self.assertEqual(linked.status_code, 201, linked.content)
        duplicate = self.employee_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.documents.id),
                "fileId": pdf_id,
                "expectedRecordVersion": 2,
            },
            format="json",
        )
        self.assertEqual(duplicate.status_code, 400, duplicate.content)
        extra = self._ready_file()
        over_count = self.employee_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.documents.id),
                "fileId": extra,
                "expectedRecordVersion": 2,
            },
            format="json",
        )
        self.assertEqual(over_count.status_code, 400, over_count.content)
        photo = self.employee_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.photos.id),
                "fileId": png_id,
                "expectedRecordVersion": 2,
            },
            format="json",
        )
        self.assertEqual(photo.status_code, 201, photo.content)

    def test_pending_foreign_and_stale_links_are_rejected(self) -> None:
        record = self._create_record()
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
        not_ready = self.employee_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.documents.id),
                "fileId": pending.json()["fileId"],
                "expectedRecordVersion": 1,
            },
            format="json",
        )
        self.assertEqual(not_ready.status_code, 400, not_ready.content)
        missing = self.employee_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.documents.id),
                "fileId": str(uuid4()),
                "expectedRecordVersion": 1,
            },
            format="json",
        )
        self.assertEqual(missing.status_code, 404, missing.content)
        other_file = self._ready_file(self.other_employee_client)
        reused = self.employee_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.documents.id),
                "fileId": other_file,
                "expectedRecordVersion": 1,
            },
            format="json",
        )
        self.assertEqual(reused.status_code, 404, reused.content)
        file_id = self._ready_file()
        stale = self.employee_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.documents.id),
                "fileId": file_id,
                "expectedRecordVersion": 9,
            },
            format="json",
        )
        self.assertEqual(stale.status_code, 409, stale.content)
        self.assertEqual(stale.json()["error"]["code"], "RECORD_VERSION_CONFLICT")

    def test_deleted_record_cannot_be_linked_after_upload(self) -> None:
        record = self._create_record()
        initiated = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/files/uploads",
            {
                "filename": "invoice.pdf",
                "contentType": "application/pdf",
                "sizeBytes": len(PDF_BYTES),
            },
            format="json",
        )
        self.assertEqual(initiated.status_code, 201, initiated.content)
        deleted = self.employee_client.delete(
            f"/api/v1/organizations/{self.organization.id}/records/{record['id']}",
            {"expectedRecordVersion": 1},
            format="json",
        )
        self.assertEqual(deleted.status_code, 200, deleted.content)
        body = initiated.json()
        _put_bytes(body["uploadUrl"], body["uploadHeaders"], PDF_BYTES)
        finalized = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/files/{body['fileId']}/finalize",
            {},
            format="json",
        )
        self.assertEqual(finalized.status_code, 200, finalized.content)
        linked = self.employee_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.documents.id),
                "fileId": body["fileId"],
                "expectedRecordVersion": 2,
            },
            format="json",
        )
        self.assertEqual(linked.status_code, 404, linked.content)
        listed = self.employee_client.get(self._attachments_url(record["id"]))
        self.assertEqual(listed.status_code, 404, listed.content)

    def test_scope_permissions_csrf_and_tenants_are_enforced(self) -> None:
        record = self._create_record()
        file_id = self._ready_file()
        linked = self.employee_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.documents.id),
                "fileId": file_id,
                "expectedRecordVersion": 1,
            },
            format="json",
        )
        self.assertEqual(linked.status_code, 201, linked.content)
        attachment_id = linked.json()["attachment"]["id"]
        foreign_read = self.other_employee_client.get(self._attachments_url(record["id"]))
        self.assertEqual(foreign_read.status_code, 404, foreign_read.content)
        foreign_write = self.other_employee_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.documents.id),
                "fileId": file_id,
                "expectedRecordVersion": 2,
            },
            format="json",
        )
        self.assertEqual(foreign_write.status_code, 404, foreign_write.content)
        owner_denied = self.owner_client.get(self._attachments_url(record["id"]))
        auditor_list = self.auditor_client.get(self._attachments_url(record["id"]))
        auditor_link = self.auditor_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.photos.id),
                "fileId": file_id,
                "expectedRecordVersion": 2,
            },
            format="json",
        )
        self.assertEqual(owner_denied.status_code, 403, owner_denied.content)
        self.assertEqual(auditor_list.status_code, 200, auditor_list.content)
        self.assertEqual(auditor_link.status_code, 403, auditor_link.content)
        csrf_client = _csrf_client()
        _login(csrf_client, self.employee.email, self.password)
        csrf_client.credentials()
        missing_csrf = csrf_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.photos.id),
                "fileId": file_id,
                "expectedRecordVersion": 2,
            },
            format="json",
        )
        self.assertEqual(missing_csrf.status_code, 403, missing_csrf.content)
        bind_tenant(self.organization)
        FieldPermission.objects.filter(
            organization=self.organization,
            field_id=self.photos.id,
            role__key="employee",
        ).update(access=FieldPermission.Access.HIDDEN)
        hidden = self.employee_client.post(
            self._attachments_url(record["id"]),
            {
                "fieldId": str(self.photos.id),
                "fileId": self._ready_file(
                    filename="photo.png",
                    content_type="image/png",
                    payload=PNG_BYTES,
                ),
                "expectedRecordVersion": 2,
            },
            format="json",
        )
        self.assertEqual(hidden.status_code, 400, hidden.content)
        self.assertNotIn(str(self.photos.id), hidden.content.decode())
        hidden_list = self.employee_client.get(self._attachments_url(record["id"]))
        self.assertEqual(
            [item["fieldId"] for item in hidden_list.json()["items"]],
            [str(self.documents.id)],
        )
        foreign_org = self.employee_client.get(
            self._attachments_url(record["id"], organization_id=self.other_org.id)
        )
        self.assertEqual(foreign_org.status_code, 404, foreign_org.content)
        missing_unlink = self.employee_client.delete(
            self._unlink_url(record["id"], str(uuid4())),
            {"expectedRecordVersion": 2},
            format="json",
        )
        self.assertEqual(missing_unlink.status_code, 404, missing_unlink.content)
        bind_tenant(self.organization)
        stored = EntityRecord.objects.get(pk=record["id"])
        self.assertEqual(stored.record_version, 2)
        self.assertEqual(attachment_id, linked.json()["attachment"]["id"])

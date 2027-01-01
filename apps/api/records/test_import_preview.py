import json
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import FieldPermission, Role
from records.models import EntityRecord, ImportPreview, RecordUniqueValue
from records.test_import_format import _xlsx_bytes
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


def _csv_file(name: str, body: str) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, body.encode("utf-8"), content_type="text/csv")


class ImportPreviewApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("import-preview-owner@example.com", self.password)
        self.builder = _activate_user("import-preview-builder@example.com", self.password)
        self.employee = _activate_user("import-preview-employee@example.com", self.password)
        self.peer = _activate_user("import-preview-peer@example.com", self.password)
        self.auditor = _activate_user("import-preview-auditor@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Import Preview Org",
            slug="import-preview-org",
        )
        bind_tenant(self.organization)
        memberships = {}
        for user in (self.builder, self.employee, self.peer, self.auditor):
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
        for user, role_key in ((self.builder, "builder"), (self.auditor, "auditor")):
            assigned = self.owner_client.post(
                f"/api/v1/organizations/{self.organization.id}/members/"
                f"{memberships[user.email].id}/roles",
                {"roleKey": role_key},
                format="json",
            )
            self.assertEqual(assigned.status_code, 200, assigned.content)
            revoked = self.owner_client.delete(
                f"/api/v1/organizations/{self.organization.id}/members/"
                f"{memberships[user.email].id}/roles/employee",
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
        self.amount = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="amount",
            label="Amount",
            field_type=EntityField.FieldType.CURRENCY,
            required=True,
            configuration={"precision": 18, "scale": 2, "currency": "INR"},
        )
        self.record_id = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="record-id",
            label="Record ID",
            field_type=EntityField.FieldType.RECORD_ID,
            read_only=True,
            unique=True,
        )
        for field in (self.title, self.amount, self.record_id):
            seed_default_field_permissions(organization=self.organization, field=field)
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={
                "formatVersion": 1,
                "entityId": str(self.entity.id),
                "alias": "request",
                "name": "Request",
                "fields": [
                    {
                        "id": str(self.title.id),
                        "alias": "title",
                        "label": "Title",
                        "fieldType": "text",
                        "readOnly": False,
                    },
                    {
                        "id": str(self.amount.id),
                        "alias": "amount",
                        "label": "Amount",
                        "fieldType": "currency",
                        "readOnly": False,
                        "configuration": {"precision": 18, "scale": 2, "currency": "INR"},
                    },
                    {
                        "id": str(self.record_id.id),
                        "alias": "record-id",
                        "label": "Record ID",
                        "fieldType": "record_id",
                        "readOnly": True,
                    },
                ],
            },
            checksum="sha256:import-preview-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.entity.active_version = self.schema_version
        self.entity.save(update_fields=["active_version", "updated_at"])
        self.builder_client = _csrf_client()
        _login(self.builder_client, self.builder.email, self.password)
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.peer_client = _csrf_client()
        _login(self.peer_client, self.peer.email, self.password)
        self.auditor_client = _csrf_client()
        _login(self.auditor_client, self.auditor.email, self.password)
        self.other_owner = _activate_user("import-preview-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Import Preview Other",
            slug="import-preview-other",
        )
        bind_tenant(self.organization)

    def _collection_url(self, organization_id=None, entity_id=None) -> str:  # type: ignore[no-untyped-def]
        return (
            f"/api/v1/organizations/{organization_id or self.organization.id}/entities/"
            f"{entity_id or self.entity.id}/imports"
        )

    def _detail_url(self, import_id, organization_id=None) -> str:  # type: ignore[no-untyped-def]
        org = organization_id or self.organization.id
        return f"/api/v1/organizations/{org}/imports/{import_id}"

    def test_employee_can_upload_csv_preview_without_creating_records(self) -> None:
        uploaded = self.employee_client.post(
            self._collection_url(),
            {"file": _csv_file("requests.csv", "Title,Amount\nPaper,12.50\n")},
            format="multipart",
        )
        self.assertEqual(uploaded.status_code, 201, uploaded.content)
        body = uploaded.json()
        self.assertEqual(body["status"], "preview")
        self.assertEqual(body["format"], "csv")
        self.assertEqual(body["headers"], ["Title", "Amount"])
        self.assertEqual(body["previewRows"], [["Paper", "12.50"]])
        self.assertEqual(body["rowCount"], 1)
        self.assertFalse(body["recordsCommitted"])
        self.assertEqual(body["policy"]["writeMode"], "create")
        self.assertFalse(body["policy"]["upsert"])
        self.assertEqual(body["policy"]["atomicity"], "all_or_nothing")
        self.assertEqual(body["policy"]["uniqueCollision"], "reject")
        self.assertEqual(body["unmappedHeaders"], [])
        mapped = {item["header"]: item["fieldId"] for item in body["mapping"]["columns"]}
        self.assertEqual(mapped["Title"], str(self.title.id))
        self.assertEqual(mapped["Amount"], str(self.amount.id))
        self.assertEqual(body["validation"]["validRowCount"], 1)
        self.assertEqual(body["validation"]["invalidRowCount"], 0)
        self.assertFalse(body["validation"]["recordsCommitted"])
        self.assertNotIn(str(self.record_id.id), {item["id"] for item in body["importableFields"]})
        bind_tenant(self.organization)
        self.assertEqual(EntityRecord.objects.filter(entity=self.entity).count(), 0)
        self.assertEqual(ImportPreview.objects.filter(entity=self.entity).count(), 1)
        fetched = self.employee_client.get(self._detail_url(body["id"]))
        self.assertEqual(fetched.status_code, 200, fetched.content)
        self.assertEqual(fetched.json()["id"], body["id"])

    def test_xlsx_preview_and_explicit_mapping_patch(self) -> None:
        uploaded = self.employee_client.post(
            self._collection_url(),
            {
                "file": SimpleUploadedFile(
                    "requests.xlsx",
                    _xlsx_bytes([["Col A", "Col B"], ["Paper", "12.50"]]),
                    content_type=(
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                    ),
                )
            },
            format="multipart",
        )
        self.assertEqual(uploaded.status_code, 201, uploaded.content)
        body = uploaded.json()
        self.assertEqual(body["format"], "xlsx")
        self.assertIsNone(body["mapping"])
        self.assertEqual(body["unmappedHeaders"], ["Col A", "Col B"])
        self.assertIsNone(body["validation"])
        patched = self.employee_client.patch(
            self._detail_url(body["id"]),
            {
                "mapping": {
                    "formatVersion": 1,
                    "columns": [
                        {"header": "Col A", "fieldId": str(self.title.id)},
                        {"header": "Col B", "fieldId": str(self.amount.id)},
                    ],
                }
            },
            format="json",
        )
        self.assertEqual(patched.status_code, 200, patched.content)
        self.assertEqual(patched.json()["unmappedHeaders"], [])
        self.assertEqual(
            [item["fieldId"] for item in patched.json()["mapping"]["columns"]],
            [str(self.title.id), str(self.amount.id)],
        )
        bind_tenant(self.organization)
        self.assertEqual(EntityRecord.objects.filter(entity=self.entity).count(), 0)
        self.assertEqual(patched.json()["validation"]["validRowCount"], 1)

    def test_preview_reports_row_errors_and_duplicate_candidates(self) -> None:
        bind_tenant(self.organization)
        self.title.unique = True
        self.title.save(update_fields=["unique", "updated_at"])
        existing = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data={str(self.title.id): "Taken", str(self.amount.id): "10.00"},
            created_by=self.employee,
            updated_by=self.employee,
        )
        RecordUniqueValue.objects.create(
            organization=self.organization,
            entity=self.entity,
            field=self.title,
            record=existing,
            canonical_value="Taken",
        )
        uploaded = self.employee_client.post(
            self._collection_url(),
            {
                "file": _csv_file(
                    "mixed.csv",
                    "Title,Amount\nBad,12.555\nTaken,10.00\nPaper,11.00\nPaper,12.00\n",
                )
            },
            format="multipart",
        )
        self.assertEqual(uploaded.status_code, 201, uploaded.content)
        validation = uploaded.json()["validation"]
        self.assertEqual(validation["invalidRowCount"], 1)
        self.assertEqual(validation["validRowCount"], 3)
        self.assertEqual(validation["errors"][0]["row"], 2)
        self.assertEqual(validation["errors"][0]["header"], "Amount")
        self.assertEqual(validation["errors"][0]["fieldId"], str(self.amount.id))
        kinds = {(item["kind"], item["row"]) for item in validation["duplicateCandidates"]}
        self.assertIn(("existing", 3), kinds)
        self.assertIn(("infile", 5), kinds)
        bind_tenant(self.organization)
        self.assertEqual(EntityRecord.objects.filter(entity=self.entity).count(), 1)

    def test_rejects_unsupported_files_system_mapping_and_hidden_fields(self) -> None:
        rejected = self.employee_client.post(
            self._collection_url(),
            {"file": _csv_file("requests.xls", "Title,Amount\nPaper,12.50\n")},
            format="multipart",
        )
        self.assertEqual(rejected.status_code, 400, rejected.content)
        uploaded = self.employee_client.post(
            self._collection_url(),
            {"file": _csv_file("requests.csv", "Title,Record ID\nPaper,abc\n")},
            format="multipart",
        )
        self.assertEqual(uploaded.status_code, 201, uploaded.content)
        preview_id = uploaded.json()["id"]
        mapped_system = self.employee_client.patch(
            self._detail_url(preview_id),
            {
                "mapping": {
                    "formatVersion": 1,
                    "columns": [
                        {"header": "Title", "fieldId": str(self.title.id)},
                        {"header": "Record ID", "fieldId": str(self.record_id.id)},
                    ],
                }
            },
            format="json",
        )
        self.assertEqual(mapped_system.status_code, 400, mapped_system.content)
        bind_tenant(self.organization)
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        FieldPermission.objects.filter(
            organization=self.organization,
            role=employee_role,
            field_id=self.amount.id,
        ).update(access=FieldPermission.Access.HIDDEN)
        hidden = self.employee_client.post(
            self._collection_url(),
            {"file": _csv_file("hidden.csv", "Title,Amount\nPaper,12.50\n")},
            format="multipart",
        )
        self.assertEqual(hidden.status_code, 201, hidden.content)
        hidden_body = hidden.json()
        importable_ids = {item["id"] for item in hidden_body["importableFields"]}
        self.assertNotIn(str(self.amount.id), importable_ids)
        mapped_hidden = self.employee_client.patch(
            self._detail_url(hidden_body["id"]),
            {
                "mapping": {
                    "formatVersion": 1,
                    "columns": [
                        {"header": "Title", "fieldId": str(self.title.id)},
                        {"header": "Amount", "fieldId": str(self.amount.id)},
                    ],
                }
            },
            format="json",
        )
        self.assertEqual(mapped_hidden.status_code, 400, mapped_hidden.content)
        self.assertNotIn(str(self.amount.id), json.dumps(mapped_hidden.json()))

    def test_authorization_csrf_tenant_and_actor_isolation(self) -> None:
        uploaded = self.employee_client.post(
            self._collection_url(),
            {"file": _csv_file("requests.csv", "Title,Amount\nPaper,12.50\n")},
            format="multipart",
        )
        self.assertEqual(uploaded.status_code, 201, uploaded.content)
        preview_id = uploaded.json()["id"]
        owner_denied = self.owner_client.post(
            self._collection_url(),
            {"file": _csv_file("owner.csv", "Title,Amount\nPaper,12.50\n")},
            format="multipart",
        )
        self.assertEqual(owner_denied.status_code, 403)
        self.assertEqual(
            self.builder_client.post(
                self._collection_url(),
                {"file": _csv_file("builder.csv", "Title,Amount\nPaper,12.50\n")},
                format="multipart",
            ).status_code,
            403,
        )
        self.assertEqual(
            self.auditor_client.post(
                self._collection_url(),
                {"file": _csv_file("auditor.csv", "Title,Amount\nPaper,12.50\n")},
                format="multipart",
            ).status_code,
            403,
        )
        peer = self.peer_client.get(self._detail_url(preview_id))
        self.assertEqual(peer.status_code, 404, peer.content)
        missing = self.employee_client.get(self._detail_url(uuid4()))
        self.assertEqual(missing.status_code, 404, missing.content)
        foreign = self.employee_client.get(
            self._detail_url(preview_id, organization_id=self.other_org.id)
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        csrf_headers = dict(self.employee_client._credentials)
        self.employee_client.credentials()
        no_csrf = self.employee_client.post(
            self._collection_url(),
            {"file": _csv_file("csrf.csv", "Title,Amount\nPaper,12.50\n")},
            format="multipart",
        )
        self.employee_client.credentials(**csrf_headers)
        self.assertEqual(no_csrf.status_code, 403)
        anonymous = APIClient()
        self.assertEqual(anonymous.get(self._detail_url(preview_id)).status_code, 401)
        bind_tenant(self.organization)
        self.application.status = Application.Status.UNPUBLISHED
        self.application.save(update_fields=["status", "updated_at"])
        blocked = self.employee_client.post(
            self._collection_url(),
            {"file": _csv_file("closed.csv", "Title,Amount\nPaper,12.50\n")},
            format="multipart",
        )
        self.assertEqual(blocked.status_code, 400, blocked.content)
        bind_tenant(self.organization)
        self.assertEqual(EntityRecord.objects.filter(entity=self.entity).count(), 0)

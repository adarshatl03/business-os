import hashlib
from urllib.request import Request, urlopen
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from files.models import StoredFile
from identity.models import User
from tenancy.models import Membership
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


class FileUploadFinalizeApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("file-finalize-owner@example.com", self.password)
        self.employee = _activate_user("file-finalize-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="File Finalize Org",
            slug="file-finalize-org",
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
        self.uploads_url = f"/api/v1/organizations/{self.organization.id}/files/uploads"

    def _initiate(self, payload: bytes = PDF_BYTES, filename: str = "invoice.pdf") -> dict:
        response = self.employee_client.post(
            self.uploads_url,
            {
                "filename": filename,
                "contentType": "application/pdf",
                "sizeBytes": len(payload),
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def _finalize_url(self, file_id: str) -> str:
        return f"/api/v1/organizations/{self.organization.id}/files/{file_id}/finalize"

    def test_finalize_verifies_object_size_and_content(self) -> None:
        initiated = self._initiate()
        _put_bytes(initiated["uploadUrl"], initiated["uploadHeaders"], PDF_BYTES)
        response = self.employee_client.post(
            self._finalize_url(initiated["fileId"]),
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        body = response.json()
        bind_tenant(self.organization)
        stored = StoredFile.objects.get(pk=initiated["fileId"])
        self.assertEqual(body["status"], StoredFile.Status.READY)
        self.assertEqual(stored.status, StoredFile.Status.READY)
        self.assertEqual(stored.size_bytes, len(PDF_BYTES))
        self.assertEqual(stored.checksum, hashlib.sha256(PDF_BYTES).hexdigest())
        self.assertEqual(stored.scan_status, StoredFile.ScanStatus.CLEAN)

    def test_missing_object_cannot_be_finalized(self) -> None:
        initiated = self._initiate()
        response = self.employee_client.post(
            self._finalize_url(initiated["fileId"]),
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.content)
        bind_tenant(self.organization)
        stored = StoredFile.objects.get(pk=initiated["fileId"])
        self.assertEqual(stored.status, StoredFile.Status.PENDING)

    def test_size_mismatch_rejects_the_upload(self) -> None:
        initiated = self._initiate()
        _put_bytes(initiated["uploadUrl"], initiated["uploadHeaders"], PDF_BYTES + b"extra")
        response = self.employee_client.post(
            self._finalize_url(initiated["fileId"]),
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.content)
        bind_tenant(self.organization)
        stored = StoredFile.objects.get(pk=initiated["fileId"])
        self.assertEqual(stored.status, StoredFile.Status.REJECTED)
        self.assertTrue(stored.checksum)

    def test_mismatched_bytes_are_rejected(self) -> None:
        fake = b"not-a-pdf-file!!"
        initiated = self._initiate(payload=fake)
        _put_bytes(initiated["uploadUrl"], initiated["uploadHeaders"], fake)
        response = self.employee_client.post(
            self._finalize_url(initiated["fileId"]),
            {},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.content)
        bind_tenant(self.organization)
        stored = StoredFile.objects.get(pk=initiated["fileId"])
        self.assertEqual(stored.status, StoredFile.Status.REJECTED)

    def test_foreign_file_and_forged_ids_are_hidden(self) -> None:
        other_owner = _activate_user("file-finalize-other@example.com", self.password)
        other_employee = _activate_user("file-finalize-other-emp@example.com", self.password)
        other = provision_organization(
            actor=other_owner,
            name="Other Finalize Org",
            slug="other-finalize-org",
        )
        bind_tenant(other)
        invitation = issue_invitation(
            actor=other_owner,
            organization=other,
            email=other_employee.email,
            role=Membership.Role.MEMBER,
        )
        accept_invitation(
            actor=other_employee,
            invitation_id=invitation.id,
            raw_token=_token_from_outbox(),
        )
        other_client = _csrf_client()
        _login(other_client, other_employee.email, self.password)
        created = other_client.post(
            f"/api/v1/organizations/{other.id}/files/uploads",
            {
                "filename": "invoice.pdf",
                "contentType": "application/pdf",
                "sizeBytes": len(PDF_BYTES),
            },
            format="json",
        )
        self.assertEqual(created.status_code, 201, created.content)
        foreign_id = created.json()["fileId"]
        hidden = self.employee_client.post(
            self._finalize_url(foreign_id),
            {},
            format="json",
        )
        self.assertEqual(hidden.status_code, 404, hidden.content)
        missing = self.employee_client.post(
            self._finalize_url(str(uuid4())),
            {},
            format="json",
        )
        self.assertEqual(missing.status_code, 404, missing.content)
        bind_tenant(other)
        stored = StoredFile.objects.get(pk=foreign_id)
        self.assertEqual(stored.status, StoredFile.Status.PENDING)

    def test_client_object_key_is_rejected(self) -> None:
        initiated = self._initiate()
        _put_bytes(initiated["uploadUrl"], initiated["uploadHeaders"], PDF_BYTES)
        response = self.employee_client.post(
            self._finalize_url(initiated["fileId"]),
            {"objectKey": f"org/{uuid4()}/files/{uuid4()}"},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.content)
        bind_tenant(self.organization)
        stored = StoredFile.objects.get(pk=initiated["fileId"])
        self.assertEqual(stored.status, StoredFile.Status.PENDING)

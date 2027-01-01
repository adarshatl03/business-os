from urllib.request import Request, urlopen

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from files.models import StoredFile
from files.scanner import EICAR_SIGNATURE, ScanResult, scan_bytes
from identity.models import User
from tenancy.models import Membership
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant

PDF_BYTES = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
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


def _put_bytes(upload_url: str, headers: dict[str, str], payload: bytes) -> None:
    request = Request(upload_url, data=payload, method="PUT", headers=headers)
    with urlopen(request, timeout=5) as uploaded:
        if uploaded.status not in {200, 201, 204}:
            raise AssertionError(uploaded.status)


class SignatureScannerTests(TestCase):
    def test_signature_scanner_detects_eicar_and_fails_closed_when_unavailable(self) -> None:
        self.assertEqual(scan_bytes(PDF_BYTES).status, ScanResult.CLEAN)
        self.assertEqual(scan_bytes(EICAR_PDF).status, ScanResult.INFECTED)
        with override_settings(MALWARE_SCANNER="missing-engine"):
            self.assertEqual(scan_bytes(PDF_BYTES).status, ScanResult.FAILED)
        with override_settings(APP_ENV="production", MALWARE_SCANNER="signature"):
            self.assertEqual(scan_bytes(PDF_BYTES).status, ScanResult.FAILED)


class FileScanApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("file-scan-owner@example.com", self.password)
        self.employee = _activate_user("file-scan-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="File Scan Org",
            slug="file-scan-org",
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

    def _upload_and_finalize(self, payload: bytes) -> StoredFile:
        initiated = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/files/uploads",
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
        finalized = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/files/{body['fileId']}/finalize",
            {},
            format="json",
        )
        self.assertEqual(finalized.status_code, 200, finalized.content)
        bind_tenant(self.organization)
        return StoredFile.objects.get(pk=body["fileId"])

    def test_clean_scan_releases_the_file(self) -> None:
        stored = self._upload_and_finalize(PDF_BYTES)
        self.assertEqual(stored.status, StoredFile.Status.READY)
        self.assertEqual(stored.scan_status, StoredFile.ScanStatus.CLEAN)

    def test_infected_scan_rejects_the_file(self) -> None:
        stored = self._upload_and_finalize(EICAR_PDF)
        self.assertEqual(stored.status, StoredFile.Status.REJECTED)
        self.assertEqual(stored.scan_status, StoredFile.ScanStatus.INFECTED)

    def test_scan_failure_keeps_the_file_quarantined(self) -> None:
        with override_settings(MALWARE_SCANNER="missing-engine"):
            stored = self._upload_and_finalize(PDF_BYTES)
        self.assertEqual(stored.status, StoredFile.Status.QUARANTINED)
        self.assertEqual(stored.scan_status, StoredFile.ScanStatus.FAILED)
        self.assertNotEqual(stored.status, StoredFile.Status.READY)

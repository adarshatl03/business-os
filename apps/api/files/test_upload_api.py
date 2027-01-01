from urllib.request import Request, urlopen
from uuid import uuid4

from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from files.models import StoredFile
from identity.models import User
from tenancy.models import Membership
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


class FileUploadInitiateApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("file-upload-owner@example.com", self.password)
        self.employee = _activate_user("file-upload-employee@example.com", self.password)
        self.auditor = _activate_user("file-upload-auditor@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="File Upload Org",
            slug="file-upload-org",
        )
        bind_tenant(self.organization)
        memberships = {}
        for user in (self.employee, self.auditor):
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
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.auditor_client = _csrf_client()
        _login(self.auditor_client, self.auditor.email, self.password)
        self.url = f"/api/v1/organizations/{self.organization.id}/files/uploads"

    def _payload(self, **overrides) -> dict:
        payload = {
            "filename": "invoice.pdf",
            "contentType": "application/pdf",
            "sizeBytes": 12,
        }
        payload.update(overrides)
        return payload

    def test_employee_can_initiate_a_private_upload(self) -> None:
        response = self.employee_client.post(self.url, self._payload(), format="json")
        self.assertEqual(response.status_code, 201, response.content)
        body = response.json()
        bind_tenant(self.organization)
        stored = StoredFile.objects.get(pk=body["fileId"])
        self.assertEqual(stored.status, StoredFile.Status.PENDING)
        self.assertEqual(stored.organization_id, self.organization.id)
        self.assertEqual(stored.uploaded_by_id, self.employee.id)
        self.assertEqual(stored.original_filename, "invoice.pdf")
        self.assertTrue(stored.object_key.startswith(f"org/{self.organization.id}/files/"))
        self.assertNotIn("invoice.pdf", stored.object_key)
        self.assertNotIn("objectKey", body)
        put = Request(
            body["uploadUrl"],
            data=b"hello-pdf-12",
            method="PUT",
            headers=body["uploadHeaders"],
        )
        with urlopen(put, timeout=5) as uploaded:
            self.assertIn(uploaded.status, {200, 201, 204})

    def test_oversize_upload_is_rejected_without_a_file_row(self) -> None:
        response = self.employee_client.post(
            self.url,
            self._payload(sizeBytes=10_485_761),
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.content)
        self.assertEqual(response.json()["error"]["code"], "VALIDATION_FAILED")
        bind_tenant(self.organization)
        self.assertEqual(StoredFile.objects.count(), 0)

    def test_disallowed_extension_and_mime_mismatch_are_rejected(self) -> None:
        executable = self.employee_client.post(
            self.url,
            self._payload(filename="payload.exe", contentType="application/octet-stream"),
            format="json",
        )
        self.assertEqual(executable.status_code, 400, executable.content)
        mismatch = self.employee_client.post(
            self.url,
            self._payload(filename="invoice.pdf", contentType="image/png"),
            format="json",
        )
        self.assertEqual(mismatch.status_code, 400, mismatch.content)
        traversal = self.employee_client.post(
            self.url,
            self._payload(filename="../invoice.pdf"),
            format="json",
        )
        self.assertEqual(traversal.status_code, 400, traversal.content)
        bind_tenant(self.organization)
        self.assertEqual(StoredFile.objects.count(), 0)

    def test_owner_and_auditor_cannot_initiate_uploads(self) -> None:
        owner = self.owner_client.post(self.url, self._payload(), format="json")
        auditor = self.auditor_client.post(self.url, self._payload(), format="json")
        self.assertEqual(owner.status_code, 403, owner.content)
        self.assertEqual(auditor.status_code, 403, auditor.content)
        bind_tenant(self.organization)
        self.assertEqual(StoredFile.objects.count(), 0)

    def test_missing_csrf_is_rejected(self) -> None:
        client = _csrf_client()
        _login(client, self.employee.email, self.password)
        client.credentials()
        response = client.post(self.url, self._payload(), format="json")
        self.assertEqual(response.status_code, 403, response.content)
        bind_tenant(self.organization)
        self.assertEqual(StoredFile.objects.count(), 0)

    def test_foreign_organization_upload_is_hidden(self) -> None:
        other_owner = _activate_user("file-upload-other@example.com", self.password)
        other = provision_organization(
            actor=other_owner,
            name="Other Upload Org",
            slug="other-upload-org",
        )
        response = self.employee_client.post(
            f"/api/v1/organizations/{other.id}/files/uploads",
            self._payload(),
            format="json",
        )
        self.assertEqual(response.status_code, 404, response.content)
        bind_tenant(self.organization)
        self.assertEqual(StoredFile.objects.count(), 0)

    def test_unauthenticated_upload_is_rejected(self) -> None:
        client = _csrf_client()
        response = client.post(self.url, self._payload(), format="json")
        self.assertEqual(response.status_code, 401, response.content)
        bind_tenant(self.organization)
        self.assertEqual(StoredFile.objects.count(), 0)

    @override_settings(MAX_FILES_PER_ORGANIZATION=1)
    def test_organization_file_quota_is_enforced(self) -> None:
        first = self.employee_client.post(self.url, self._payload(), format="json")
        self.assertEqual(first.status_code, 201, first.content)
        second = self.employee_client.post(
            self.url,
            self._payload(filename="receipt.pdf"),
            format="json",
        )
        self.assertEqual(second.status_code, 409, second.content)
        self.assertEqual(second.json()["error"]["code"], "QUOTA_EXCEEDED")
        bind_tenant(self.organization)
        self.assertEqual(StoredFile.objects.count(), 1)

    def test_unknown_keys_are_rejected(self) -> None:
        response = self.employee_client.post(
            self.url,
            {**self._payload(), "objectKey": f"org/{uuid4()}/files/{uuid4()}"},
            format="json",
        )
        self.assertEqual(response.status_code, 400, response.content)
        bind_tenant(self.organization)
        self.assertEqual(StoredFile.objects.count(), 0)

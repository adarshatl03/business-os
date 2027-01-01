from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from records.models import EntityRecord, RecordUniqueValue
from records.spreadsheet import neutralize_spreadsheet_cell
from records.test_import_preview import _csrf_client, _csv_file, _login
from tenancy.models import Membership, Workspace
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant


def _activate_user(email: str, password: str) -> User:
    user = User.objects.create_user(email, password)
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


def _token_from_outbox() -> str:
    body = mail.outbox[-1].body
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    return lines[2]


class ImportErrorReportTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("import-error-owner@example.com", self.password)
        self.employee = _activate_user("import-error-employee@example.com", self.password)
        self.peer = _activate_user("import-error-peer@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Import Error Org",
            slug="import-error-org",
        )
        bind_tenant(self.organization)
        for user in (self.employee, self.peer):
            invitation = issue_invitation(
                actor=self.owner,
                organization=self.organization,
                email=user.email,
                role=Membership.Role.MEMBER,
            )
            accept_invitation(
                actor=user,
                invitation_id=invitation.id,
                raw_token=_token_from_outbox(),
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
        self.title = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            required=True,
            unique=True,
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
        for field in (self.title, self.amount):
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
                        "unique": True,
                    },
                    {
                        "id": str(self.amount.id),
                        "alias": "amount",
                        "label": "Amount",
                        "fieldType": "currency",
                        "readOnly": False,
                        "configuration": {"precision": 18, "scale": 2, "currency": "INR"},
                    },
                ],
            },
            checksum="sha256:import-error-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.entity.active_version = self.schema_version
        self.entity.save(update_fields=["active_version", "updated_at"])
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
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.peer_client = _csrf_client()
        _login(self.peer_client, self.peer.email, self.password)
        bind_tenant(self.organization)

    def test_error_report_lists_row_errors_and_neutralizes_formulas(self) -> None:
        uploaded = self.employee_client.post(
            (f"/api/v1/organizations/{self.organization.id}/entities/{self.entity.id}/imports"),
            {
                "file": _csv_file(
                    "mixed.csv",
                    "Title,Amount\nPaper,=CMD\nTaken,10.00\nPaper,11.00\nPaper,12.00\n",
                )
            },
            format="multipart",
        )
        self.assertEqual(uploaded.status_code, 201, uploaded.content)
        preview_id = uploaded.json()["id"]
        report = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/imports/{preview_id}/errors"
        )
        self.assertEqual(report.status_code, 200, report.content)
        self.assertEqual(report["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("attachment; filename=", report["Content-Disposition"])
        body = report.content.decode("utf-8")
        self.assertIn("row,header,fieldId,kind,message,value", body)
        self.assertIn("'=CMD", body)
        self.assertNotRegex(body, r"(^|,)=CMD")
        self.assertIn("existing", body)
        self.assertIn("infile", body)
        peer = self.peer_client.get(
            f"/api/v1/organizations/{self.organization.id}/imports/{preview_id}/errors"
        )
        self.assertEqual(peer.status_code, 404, peer.content)
        anonymous = APIClient()
        self.assertEqual(
            anonymous.get(
                f"/api/v1/organizations/{self.organization.id}/imports/{preview_id}/errors"
            ).status_code,
            401,
        )
        bind_tenant(self.organization)
        self.assertEqual(
            EntityRecord.objects.filter(entity=self.entity, deleted_at__isnull=True).count(),
            1,
        )

    def test_formula_prefixes_are_neutralized(self) -> None:
        self.assertEqual(neutralize_spreadsheet_cell("=1+1"), "'=1+1")
        self.assertEqual(neutralize_spreadsheet_cell("+SUM(A1)"), "'+SUM(A1)")
        self.assertEqual(neutralize_spreadsheet_cell("-2"), "'-2")
        self.assertEqual(neutralize_spreadsheet_cell("@cmd"), "'@cmd")
        self.assertEqual(neutralize_spreadsheet_cell("Paper"), "Paper")
        self.assertEqual(neutralize_spreadsheet_cell("  =1+1"), "'  =1+1")

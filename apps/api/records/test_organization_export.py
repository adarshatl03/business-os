from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from files.models import RecordAttachment, StoredFile
from identity.models import User
from policy.models import FieldPermission, PermissionPolicy, Role
from records.models import EntityRecord
from tenancy.models import Organization, Workspace
from tenancy.services import provision_organization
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


class OrganizationDataExportTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("org-export-owner@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Org Export",
            slug="org-export",
        )
        bind_tenant(self.organization)
        workspace = Workspace.objects.get(organization=self.organization, is_default=True)
        application = Application.objects.create(
            organization=self.organization,
            workspace=workspace,
            name="Requests",
            slug="requests",
        )
        self.entity = Entity.objects.create(
            organization=self.organization,
            application=application,
            name="Request",
            alias="request",
        )
        self.title = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
        )
        self.salary = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="salary",
            label="Salary",
            field_type=EntityField.FieldType.TEXT,
        )
        self.documents = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="documents",
            label="Documents",
            field_type=EntityField.FieldType.ATTACHMENT,
            configuration={"maxFiles": 1, "maxFileBytes": 64},
        )
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": [{"id": "title"}]},
            checksum="sha256:org-export-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.entity.active_version = self.schema_version
        self.entity.save(update_fields=["active_version", "updated_at"])
        self.record = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data={str(self.title.id): "Paper", str(self.salary.id): "hidden-salary"},
            created_by=self.owner,
            updated_by=self.owner,
        )
        self.other_owner = _activate_user("org-export-other@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Org Export Other",
            slug="org-export-other",
        )
        bind_tenant(self.other_org)
        other_workspace = Workspace.objects.get(organization=self.other_org, is_default=True)
        other_application = Application.objects.create(
            organization=self.other_org,
            workspace=other_workspace,
            name="Requests",
            slug="requests",
        )
        other_entity = Entity.objects.create(
            organization=self.other_org,
            application=other_application,
            name="Request",
            alias="request",
        )
        other_schema = EntityVersion.objects.create(
            organization=self.other_org,
            entity=other_entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:org-export-b",
            published_by=self.other_owner,
            published_at=timezone.now(),
        )
        EntityRecord.objects.create(
            organization=self.other_org,
            entity=other_entity,
            schema_version=other_schema,
            data={},
            created_by=self.other_owner,
            updated_by=self.other_owner,
        )
        bind_tenant(self.organization)
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)

    def _grant_owner_record_export(self) -> None:
        bind_tenant(self.organization)
        owner_role = Role.objects.get(organization=self.organization, key="owner")
        for action, predicate in (
            ("record.read", {"record_scope": "all"}),
            ("record.export", {"record_scope": "all"}),
        ):
            PermissionPolicy.objects.create(
                organization=self.organization,
                role=owner_role,
                scope_type=PermissionPolicy.ScopeType.ORGANIZATION,
                action=action,
                effect=PermissionPolicy.Effect.ALLOW,
                predicate=predicate,
            )
        FieldPermission.objects.create(
            organization=self.organization,
            role=owner_role,
            field_id=self.title.id,
            access=FieldPermission.Access.READ,
        )
        FieldPermission.objects.create(
            organization=self.organization,
            role=owner_role,
            field_id=self.salary.id,
            access=FieldPermission.Access.HIDDEN,
        )
        FieldPermission.objects.create(
            organization=self.organization,
            role=owner_role,
            field_id=self.documents.id,
            access=FieldPermission.Access.READ,
        )
        self.organization.policy_revision += 1
        self.organization.save(update_fields=["policy_revision", "updated_at"])
        cache.clear()

    def _export(self) -> dict:
        response = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/export",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def test_owner_without_record_grants_gets_empty_data_sections(self) -> None:
        payload = self._export()
        self.assertEqual(payload["records"], [])
        self.assertEqual(payload["schemaVersions"], [])
        self.assertEqual(payload["files"], [])
        self.assertNotIn(str(self.record.id), str(payload))

    def test_granted_owner_export_masks_fields_and_stays_in_tenant(self) -> None:
        self._grant_owner_record_export()
        bind_tenant(self.organization)
        sensitive = StoredFile.objects.create(
            organization=self.organization,
            uploaded_by=self.owner,
            object_key=f"org/{self.organization.id}/files/sensitive",
            original_filename="secret.pdf",
            content_type="application/pdf",
            classification=StoredFile.Classification.SENSITIVE,
            size_bytes=12,
            checksum="sha256:sensitive",
            status=StoredFile.Status.READY,
            scan_status=StoredFile.ScanStatus.CLEAN,
        )
        attached = StoredFile.objects.create(
            organization=self.organization,
            uploaded_by=self.other_owner,
            object_key=f"org/{self.organization.id}/files/invoice",
            original_filename="invoice.pdf",
            content_type="application/pdf",
            classification=StoredFile.Classification.STANDARD,
            size_bytes=16,
            checksum="sha256:invoice",
            status=StoredFile.Status.READY,
            scan_status=StoredFile.ScanStatus.CLEAN,
        )
        link = RecordAttachment.objects.create(
            organization=self.organization,
            record=self.record,
            field=self.documents,
            file=attached,
            created_by=self.owner,
        )
        payload = self._export()
        self.assertEqual(len(payload["records"]), 1)
        exported = payload["records"][0]
        self.assertEqual(exported["id"], str(self.record.id))
        self.assertEqual(exported["schemaVersionId"], str(self.schema_version.id))
        self.assertEqual(exported["data"][str(self.title.id)], "Paper")
        self.assertNotIn(str(self.salary.id), exported["data"])
        self.assertNotIn("hidden-salary", str(payload))
        self.assertEqual(payload["schemaVersions"][0]["id"], str(self.schema_version.id))
        self.assertEqual(payload["schemaVersions"][0]["schema"]["alias"], "request")
        file_ids = {item["id"] for item in payload["files"]}
        self.assertEqual(file_ids, {str(sensitive.id), str(attached.id)})
        sensitive_export = next(
            item for item in payload["files"] if item["id"] == str(sensitive.id)
        )
        self.assertNotIn("checksum", sensitive_export)
        attached_export = next(item for item in payload["files"] if item["id"] == str(attached.id))
        self.assertEqual(attached_export["checksum"], "sha256:invoice")
        self.assertEqual(payload["attachments"][0]["id"], str(link.id))
        self.assertEqual(payload["attachments"][0]["fileId"], str(attached.id))
        self.assertNotIn("object_key", str(payload))
        self.assertNotIn("org-export-other", str(payload))
        bind_tenant(self.other_org)
        self.assertEqual(Organization.objects.filter(pk=self.other_org.id).count(), 1)
        self.assertEqual(
            EntityRecord.objects.filter(organization=self.other_org).count(),
            1,
        )

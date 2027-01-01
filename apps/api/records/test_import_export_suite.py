from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from policy.field_masks import seed_default_field_permissions
from policy.models import FieldPermission, PermissionPolicy, Role
from records.import_jobs import (
    enqueue_import_commit,
    process_import_job,
    process_queued_import_jobs,
)
from records.models import EntityRecord, RecordUniqueValue
from records.test_import_preview import _csrf_client, _csv_file, _login
from tenancy.models import Membership, Workspace
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant

from .test_import_jobs import _activate_user, _token_from_outbox


class ImportExportIntegrityTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("suite-owner@example.com", self.password)
        self.employee = _activate_user("suite-employee@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Suite Org",
            slug="suite-org",
        )
        bind_tenant(self.organization)
        invitation = issue_invitation(
            actor=self.owner,
            organization=self.organization,
            email=self.employee.email,
            role=Membership.Role.MEMBER,
        )
        self.employee_membership = accept_invitation(
            actor=self.employee,
            invitation_id=invitation.id,
            raw_token=_token_from_outbox(),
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
        self.notes = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="notes",
            label="Notes",
            field_type=EntityField.FieldType.TEXT,
        )
        for field in (self.title, self.amount, self.notes):
            seed_default_field_permissions(organization=self.organization, field=field)
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        self.export_policy = PermissionPolicy.objects.create(
            organization=self.organization,
            role=employee_role,
            scope_type=PermissionPolicy.ScopeType.ORGANIZATION,
            action="record.export",
            effect=PermissionPolicy.Effect.ALLOW,
            predicate={"record_scope": "own"},
        )
        self.organization.policy_revision += 1
        self.organization.save(update_fields=["policy_revision", "updated_at"])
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
                        "id": str(self.notes.id),
                        "alias": "notes",
                        "label": "Notes",
                        "fieldType": "text",
                        "readOnly": False,
                    },
                ],
            },
            checksum="sha256:suite-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.entity.active_version = self.schema_version
        self.entity.save(update_fields=["active_version", "updated_at"])
        self.own = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data={
                str(self.title.id): "=CMD",
                str(self.amount.id): "12.50",
                str(self.notes.id): "visible-note",
            },
            created_by=self.employee,
            updated_by=self.employee,
        )
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        self.other_owner = _activate_user("suite-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Suite Other",
            slug="suite-other",
        )
        bind_tenant(self.organization)

    def _upload(self, body: str) -> dict:
        uploaded = self.employee_client.post(
            (f"/api/v1/organizations/{self.organization.id}/entities/{self.entity.id}/imports"),
            {"file": _csv_file("requests.csv", body)},
            format="multipart",
        )
        self.assertEqual(uploaded.status_code, 201, uploaded.content)
        return uploaded.json()

    def _commit(self, preview_id: str, key: str = "suite-commit-1"):
        return self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/imports/{preview_id}/commit",
            {"schemaVersionId": str(self.schema_version.id)},
            format="json",
            HTTP_IDEMPOTENCY_KEY=key,
        )

    def _live_count(self) -> int:
        bind_tenant(self.organization)
        return EntityRecord.objects.filter(entity=self.entity, deleted_at__isnull=True).count()

    def test_invalid_rows_and_duplicates_refuse_commit(self) -> None:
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
        invalid = self._upload("Title,Amount\nBad,12.555\n")
        refused_invalid = self._commit(invalid["id"], key="suite-invalid-1")
        self.assertEqual(refused_invalid.status_code, 400, refused_invalid.content)
        duplicate = self._upload("Title,Amount\nTaken,10.00\n")
        refused_duplicate = self._commit(duplicate["id"], key="suite-dup-1")
        self.assertEqual(refused_duplicate.status_code, 400, refused_duplicate.content)
        self.assertEqual(self._live_count(), 2)
        report = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/imports/{invalid['id']}/errors"
        )
        self.assertEqual(report.status_code, 200, report.content)
        self.assertIn("12.555", report.content.decode())

    def test_partial_failure_compensates_and_retry_recovers_queued_work(self) -> None:
        bind_tenant(self.organization)
        self.title.unique = True
        self.title.save(update_fields=["unique", "updated_at"])
        preview = self._upload("Title,Amount\nPaper,12.50\nPens,3.00\n")
        bind_tenant(self.organization)
        queued = enqueue_import_commit(
            organization=self.organization,
            actor=self.employee,
            membership=self.employee_membership,
            preview_id=preview["id"],
            idempotency_key="suite-fail-1",
        )
        existing = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data={str(self.title.id): "Pens", str(self.amount.id): "9.00"},
            created_by=self.employee,
            updated_by=self.employee,
        )
        RecordUniqueValue.objects.create(
            organization=self.organization,
            entity=self.entity,
            field=self.title,
            record=existing,
            canonical_value="Pens",
        )
        failed = process_import_job(organization_id=self.organization.id, job_id=queued["id"])
        self.assertIsNotNone(failed)
        assert failed is not None
        self.assertEqual(failed["status"], "failed")
        self.assertFalse(failed["recordsCommitted"])
        bind_tenant(self.organization)
        live_titles = [
            record.data.get(str(self.title.id))
            for record in EntityRecord.objects.filter(
                entity=self.entity,
                deleted_at__isnull=True,
            )
        ]
        self.assertEqual(sorted(live_titles), ["=CMD", "Pens"])
        retry_preview = self._upload("Title,Amount\nClips,1.00\n")
        bind_tenant(self.organization)
        retry_job = enqueue_import_commit(
            organization=self.organization,
            actor=self.employee,
            membership=self.employee_membership,
            preview_id=retry_preview["id"],
            idempotency_key="suite-retry-1",
        )
        self.assertEqual(retry_job["status"], "queued")
        processed = process_queued_import_jobs(organization=self.organization)
        self.assertEqual(processed, 1)
        replay = self._commit(retry_preview["id"], key="suite-retry-1")
        self.assertEqual(replay.status_code, 202, replay.content)
        self.assertEqual(replay.json()["id"], str(retry_job["id"]))
        self.assertEqual(replay.json()["status"], "succeeded")
        bind_tenant(self.organization)
        self.assertEqual(
            EntityRecord.objects.filter(
                entity=self.entity,
                data__contains={str(self.title.id): "Clips"},
                deleted_at__isnull=True,
            ).count(),
            1,
        )

    def test_permission_changes_during_export_reapply_on_download(self) -> None:
        created = self.employee_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/entities/"
                f"{self.entity.id}/records/export"
            ),
            {"mode": "all"},
            format="json",
        )
        self.assertEqual(created.status_code, 202, created.content)
        export_id = created.json()["id"]
        first = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/exports/{export_id}/download"
        )
        self.assertEqual(first.status_code, 200, first.content)
        first_body = first.content.decode()
        self.assertIn("visible-note", first_body)
        self.assertIn("'=CMD", first_body)
        self.assertNotRegex(first_body, r"(^|,)=CMD")
        bind_tenant(self.organization)
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        FieldPermission.objects.filter(
            organization=self.organization,
            role=employee_role,
            field_id=self.notes.id,
        ).update(access=FieldPermission.Access.HIDDEN)
        self.organization.policy_revision += 1
        self.organization.save(update_fields=["policy_revision", "updated_at"])
        cache.clear()
        masked = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/exports/{export_id}/download"
        )
        self.assertEqual(masked.status_code, 200, masked.content)
        masked_body = masked.content.decode()
        self.assertNotIn("visible-note", masked_body)
        self.assertNotIn(str(self.notes.id), masked_body)
        bind_tenant(self.organization)
        self.export_policy.delete()
        self.organization.policy_revision += 1
        self.organization.save(update_fields=["policy_revision", "updated_at"])
        cache.clear()
        denied = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/exports/{export_id}/download"
        )
        self.assertEqual(denied.status_code, 403, denied.content)

    def test_cross_tenant_ids_stay_hidden_and_formulas_stay_neutralized(self) -> None:
        preview = self._upload("Title,Amount\nPaper,12.50\n")
        committed = self._commit(preview["id"], key="suite-ok-1")
        self.assertEqual(committed.status_code, 202, committed.content)
        exported = self.employee_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/entities/"
                f"{self.entity.id}/records/export"
            ),
            {"mode": "all"},
            format="json",
        )
        self.assertEqual(exported.status_code, 202, exported.content)
        download = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/exports/{exported.json()['id']}/download"
        )
        self.assertEqual(download.status_code, 200, download.content)
        self.assertIn("'=CMD", download.content.decode())
        foreign_job = self.employee_client.get(
            f"/api/v1/organizations/{self.other_org.id}/import-jobs/{committed.json()['id']}"
        )
        self.assertEqual(foreign_job.status_code, 404, foreign_job.content)
        foreign_errors = self.employee_client.get(
            f"/api/v1/organizations/{self.other_org.id}/imports/{preview['id']}/errors"
        )
        self.assertEqual(foreign_errors.status_code, 404, foreign_errors.content)
        foreign_export = self.employee_client.get(
            f"/api/v1/organizations/{self.other_org.id}/exports/{exported.json()['id']}/download"
        )
        self.assertEqual(foreign_export.status_code, 404, foreign_export.content)
        other_client = _csrf_client()
        _login(other_client, self.other_owner.email, self.password)
        other_export = other_client.post(
            f"/api/v1/organizations/{self.other_org.id}/export",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(other_export.status_code, 200, other_export.content)
        self.assertNotIn(str(self.own.id), other_export.content.decode())
        self.assertNotIn("=CMD", other_export.content.decode())
        bind_tenant(self.organization)
        owner_role = Role.objects.get(organization=self.organization, key="owner")
        for action in ("record.read", "record.export"):
            PermissionPolicy.objects.create(
                organization=self.organization,
                role=owner_role,
                scope_type=PermissionPolicy.ScopeType.ORGANIZATION,
                action=action,
                effect=PermissionPolicy.Effect.ALLOW,
                predicate={"record_scope": "all"},
            )
        FieldPermission.objects.create(
            organization=self.organization,
            role=owner_role,
            field_id=self.title.id,
            access=FieldPermission.Access.READ,
        )
        self.organization.policy_revision += 1
        self.organization.save(update_fields=["policy_revision", "updated_at"])
        cache.clear()
        granted = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/export",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(granted.status_code, 200, granted.content)
        self.assertIn(str(self.own.id), granted.content.decode())
        bind_tenant(self.organization)
        PermissionPolicy.objects.filter(
            organization=self.organization,
            role=owner_role,
            action="record.export",
        ).delete()
        self.organization.policy_revision += 1
        self.organization.save(update_fields=["policy_revision", "updated_at"])
        cache.clear()
        revoked = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/export",
            {"password": self.password},
            format="json",
        )
        self.assertEqual(revoked.status_code, 200, revoked.content)
        self.assertEqual(revoked.json()["records"], [])
        self.assertNotIn(str(self.own.id), revoked.content.decode())

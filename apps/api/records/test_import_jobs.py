from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import FieldPermission, Role
from records.import_jobs import enqueue_import_commit, process_import_job
from records.models import EntityRecord, ImportJob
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


class ImportJobApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("import-job-owner@example.com", self.password)
        self.employee = _activate_user("import-job-employee@example.com", self.password)
        self.peer = _activate_user("import-job-peer@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Import Job Org",
            slug="import-job-org",
        )
        bind_tenant(self.organization)
        memberships = {}
        for user in (self.employee, self.peer):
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
        self.employee_membership = memberships[self.employee.email]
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
            checksum="sha256:import-job-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.entity.active_version = self.schema_version
        self.entity.save(update_fields=["active_version", "updated_at"])
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.peer_client = _csrf_client()
        _login(self.peer_client, self.peer.email, self.password)
        self.owner_client = _csrf_client()
        _login(self.owner_client, self.owner.email, self.password)
        self.other_owner = _activate_user("import-job-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Import Job Other",
            slug="import-job-other",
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

    def _commit(self, preview_id: str, key: str = "import-commit-1"):
        return self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/imports/{preview_id}/commit",
            {"schemaVersionId": str(self.schema_version.id)},
            format="json",
            HTTP_IDEMPOTENCY_KEY=key,
        )

    def test_commit_creates_records_and_replays_idempotent_job(self) -> None:
        preview = self._upload("Title,Amount\nPaper,12.50\nPens,3.00\n")
        missing = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/imports/{preview['id']}/commit",
            {},
            format="json",
        )
        self.assertEqual(missing.status_code, 400, missing.content)
        committed = self._commit(preview["id"])
        self.assertEqual(committed.status_code, 202, committed.content)
        body = committed.json()
        self.assertEqual(body["status"], "succeeded")
        self.assertTrue(body["recordsCommitted"])
        self.assertEqual(body["createdCount"], 2)
        self.assertEqual(body["processedCount"], 2)
        self.assertNotIn("createdRecordIds", body)
        bind_tenant(self.organization)
        self.assertEqual(
            EntityRecord.objects.filter(entity=self.entity, deleted_at__isnull=True).count(),
            2,
        )
        replay = self._commit(preview["id"])
        self.assertEqual(replay.status_code, 202, replay.content)
        self.assertEqual(replay.json()["id"], body["id"])
        reused = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/imports/{preview['id']}/commit",
            {},
            format="json",
            HTTP_IDEMPOTENCY_KEY="import-commit-1",
        )
        self.assertEqual(reused.status_code, 202, reused.content)
        other = self._upload("Title,Amount\nClips,1.00\n")
        conflict = self._commit(other["id"], key="import-commit-1")
        self.assertEqual(conflict.status_code, 409, conflict.content)
        self.assertEqual(conflict.json()["error"]["code"], "IDEMPOTENCY_KEY_REUSED")
        status = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/import-jobs/{body['id']}"
        )
        self.assertEqual(status.status_code, 200, status.content)
        self.assertEqual(status.json()["status"], "succeeded")

    @override_settings(IMPORT_BATCH_SIZE=1)
    def test_bounded_batches_cancel_and_compensate(self) -> None:
        preview = self._upload("Title,Amount\nPaper,12.50\nPens,3.00\nClips,1.00\n")
        bind_tenant(self.organization)
        queued = enqueue_import_commit(
            organization=self.organization,
            actor=self.employee,
            membership=self.employee_membership,
            preview_id=preview["id"],
            idempotency_key="import-batch-1",
            schema_version_id=self.schema_version.id,
        )
        self.assertEqual(queued["status"], "queued")
        first = process_import_job(
            organization_id=self.organization.id,
            job_id=queued["id"],
            max_batches=1,
        )
        self.assertIsNotNone(first)
        assert first is not None
        self.assertEqual(first["status"], "running")
        self.assertEqual(first["processedCount"], 1)
        self.assertFalse(first["recordsCommitted"])
        cancelled = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/import-jobs/{queued['id']}/cancel",
            {},
            format="json",
        )
        self.assertEqual(cancelled.status_code, 200, cancelled.content)
        self.assertEqual(cancelled.json()["status"], "cancelled")
        self.assertFalse(cancelled.json()["recordsCommitted"])
        bind_tenant(self.organization)
        self.assertEqual(
            EntityRecord.objects.filter(entity=self.entity, deleted_at__isnull=True).count(),
            0,
        )
        job = ImportJob.objects.get(pk=queued["id"])
        self.assertEqual(job.created_record_ids, [])

    def test_cancel_queued_job_and_reject_invalid_or_foreign_access(self) -> None:
        preview = self._upload("Title,Amount\nPaper,12.50\n")
        bind_tenant(self.organization)
        queued = enqueue_import_commit(
            organization=self.organization,
            actor=self.employee,
            membership=self.employee_membership,
            preview_id=preview["id"],
            idempotency_key="import-cancel-1",
        )
        cancelled = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/import-jobs/{queued['id']}/cancel",
            {},
            format="json",
        )
        self.assertEqual(cancelled.status_code, 200, cancelled.content)
        self.assertEqual(cancelled.json()["status"], "cancelled")
        bind_tenant(self.organization)
        self.assertEqual(EntityRecord.objects.filter(entity=self.entity).count(), 0)
        peer = self.peer_client.get(
            f"/api/v1/organizations/{self.organization.id}/import-jobs/{queued['id']}"
        )
        self.assertEqual(peer.status_code, 404, peer.content)
        foreign = self.employee_client.get(
            f"/api/v1/organizations/{self.other_org.id}/import-jobs/{queued['id']}"
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        owner = self.owner_client.post(
            f"/api/v1/organizations/{self.organization.id}/imports/{preview['id']}/commit",
            {},
            format="json",
            HTTP_IDEMPOTENCY_KEY="import-owner-1",
        )
        self.assertEqual(owner.status_code, 403, owner.content)
        csrf_headers = dict(self.employee_client._credentials)
        self.employee_client.credentials()
        no_csrf = self.employee_client.post(
            f"/api/v1/organizations/{self.organization.id}/import-jobs/{queued['id']}/cancel",
            {},
            format="json",
        )
        self.employee_client.credentials(**csrf_headers)
        self.assertEqual(no_csrf.status_code, 403)
        anonymous = APIClient()
        self.assertEqual(
            anonymous.get(
                f"/api/v1/organizations/{self.organization.id}/import-jobs/{queued['id']}"
            ).status_code,
            401,
        )

    def test_failed_commit_rolls_back_created_records(self) -> None:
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
            idempotency_key="import-fail-1",
        )
        existing = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data={str(self.title.id): "Pens", str(self.amount.id): "9.00"},
            created_by=self.employee,
            updated_by=self.employee,
        )
        from records.models import RecordUniqueValue

        RecordUniqueValue.objects.create(
            organization=self.organization,
            entity=self.entity,
            field=self.title,
            record=existing,
            canonical_value="Pens",
        )
        failed = process_import_job(
            organization_id=self.organization.id,
            job_id=queued["id"],
        )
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
        self.assertEqual(live_titles, ["Pens"])

    def _hide_amount(self) -> None:
        bind_tenant(self.organization)
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        FieldPermission.objects.filter(
            organization=self.organization,
            role=employee_role,
            field_id=self.amount.id,
        ).update(access=FieldPermission.Access.HIDDEN)
        self.organization.policy_revision += 1
        self.organization.save(update_fields=["policy_revision", "updated_at"])
        cache.clear()

    def test_commit_rejects_fields_hidden_after_mapping(self) -> None:
        preview = self._upload("Title,Amount\nPaper,12.50\n")
        self._hide_amount()
        blocked = self._commit(preview["id"], key="import-hidden-1")
        self.assertEqual(blocked.status_code, 400, blocked.content)
        self.assertNotIn(str(self.amount.id), blocked.content.decode())
        bind_tenant(self.organization)
        self.assertEqual(
            EntityRecord.objects.filter(entity=self.entity, deleted_at__isnull=True).count(),
            0,
        )

    def test_queued_job_compensates_when_a_mapped_field_is_hidden(self) -> None:
        preview = self._upload("Title,Amount\nPaper,12.50\n")
        bind_tenant(self.organization)
        queued = enqueue_import_commit(
            organization=self.organization,
            actor=self.employee,
            membership=self.employee_membership,
            preview_id=preview["id"],
            idempotency_key="import-hidden-queued-1",
            schema_version_id=self.schema_version.id,
        )
        self.assertEqual(queued["status"], "queued")
        self._hide_amount()
        failed = process_import_job(
            organization_id=self.organization.id,
            job_id=queued["id"],
        )
        self.assertIsNotNone(failed)
        assert failed is not None
        self.assertEqual(failed["status"], "failed")
        self.assertFalse(failed["recordsCommitted"])
        bind_tenant(self.organization)
        self.assertEqual(
            EntityRecord.objects.filter(entity=self.entity, deleted_at__isnull=True).count(),
            0,
        )
        self.assertNotIn(str(self.amount.id), str(failed))

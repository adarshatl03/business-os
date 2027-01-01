from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from policy.field_masks import seed_default_field_permissions
from policy.models import PermissionPolicy, Role
from records.export_records import cleanup_expired_export_artifacts
from records.models import ExportArtifact
from records.test_export_records import _activate_user, _csrf_client, _login, _token_from_outbox
from tenancy.models import Membership, Workspace
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant


class ExportArtifactApiTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.password = "synthetic-pass-1"
        self.owner = _activate_user("export-art-owner@example.com", self.password)
        self.employee = _activate_user("export-art-employee@example.com", self.password)
        self.peer = _activate_user("export-art-peer@example.com", self.password)
        self.organization = provision_organization(
            actor=self.owner,
            name="Export Artifact Org",
            slug="export-artifact-org",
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
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        seed_default_field_permissions(organization=self.organization, field=self.title)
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
        schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:export-art-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        from records.models import EntityRecord

        EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=schema_version,
            data={str(self.title.id): "Paper"},
            created_by=self.employee,
            updated_by=self.employee,
        )
        self.employee_client = _csrf_client()
        _login(self.employee_client, self.employee.email, self.password)
        self.peer_client = _csrf_client()
        _login(self.peer_client, self.peer.email, self.password)
        self.other_owner = _activate_user("export-art-foreign@example.com", self.password)
        self.other_org = provision_organization(
            actor=self.other_owner,
            name="Export Artifact Other",
            slug="export-artifact-other",
        )
        bind_tenant(self.organization)

    def _create(self) -> dict:
        created = self.employee_client.post(
            (
                f"/api/v1/organizations/{self.organization.id}/entities/"
                f"{self.entity.id}/records/export"
            ),
            {"mode": "all"},
            format="json",
        )
        self.assertEqual(created.status_code, 202, created.content)
        return created.json()

    def test_download_reauthorizes_and_hides_foreign_or_expired_artifacts(self) -> None:
        artifact = self._create()
        status = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/exports/{artifact['id']}"
        )
        self.assertEqual(status.status_code, 200, status.content)
        self.assertEqual(status.json()["rowCount"], 1)
        peer = self.peer_client.get(
            f"/api/v1/organizations/{self.organization.id}/exports/{artifact['id']}/download"
        )
        self.assertEqual(peer.status_code, 404, peer.content)
        foreign = self.employee_client.get(
            f"/api/v1/organizations/{self.other_org.id}/exports/{artifact['id']}/download"
        )
        self.assertEqual(foreign.status_code, 404, foreign.content)
        bind_tenant(self.organization)
        row = ExportArtifact.objects.get(pk=artifact["id"])
        row.expires_at = timezone.now() - timedelta(seconds=1)
        row.save(update_fields=["expires_at", "updated_at"])
        expired = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/exports/{artifact['id']}/download"
        )
        self.assertEqual(expired.status_code, 404, expired.content)
        anonymous = APIClient()
        self.assertEqual(
            anonymous.get(
                f"/api/v1/organizations/{self.organization.id}/exports/{artifact['id']}"
            ).status_code,
            401,
        )

    def test_revoked_export_grant_blocks_download(self) -> None:
        artifact = self._create()
        bind_tenant(self.organization)
        self.export_policy.delete()
        self.organization.policy_revision += 1
        self.organization.save(update_fields=["policy_revision", "updated_at"])
        cache.clear()
        denied = self.employee_client.get(
            f"/api/v1/organizations/{self.organization.id}/exports/{artifact['id']}/download"
        )
        self.assertEqual(denied.status_code, 403, denied.content)

    def test_cleanup_deletes_expired_artifacts(self) -> None:
        artifact = self._create()
        bind_tenant(self.organization)
        row = ExportArtifact.objects.get(pk=artifact["id"])
        row.expires_at = timezone.now() - timedelta(seconds=1)
        row.save(update_fields=["expires_at", "updated_at"])
        deleted = cleanup_expired_export_artifacts(organization=self.organization)
        self.assertEqual(deleted, 1)
        self.assertFalse(ExportArtifact.objects.filter(pk=artifact["id"]).exists())


class ExportArtifactCleanupCommandTests(TestCase):
    def test_cleanup_command_is_registered(self) -> None:
        from django.core.management import get_commands

        self.assertIn("cleanup_exports", get_commands())

from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from policy.models import FieldPermission, Role
from records.models import EntityRecord, SavedFilter
from records.saved_filters import (
    create_saved_filter,
    execute_saved_filter,
    list_saved_filters,
    load_saved_filter,
)
from tenancy.models import Membership, Workspace
from tenancy.services import accept_invitation, issue_invitation, provision_organization
from tenancy.testing import bind_tenant


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


def _token_from_outbox() -> str:
    body = mail.outbox[-1].body
    lines = [line.strip() for line in body.splitlines() if line.strip()]
    return lines[2]


class SavedFilterTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.owner = _activate_user("saved-filter-owner@example.com")
        self.employee = _activate_user("saved-filter-employee@example.com")
        self.peer = _activate_user("saved-filter-peer@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Saved Filter Org",
            slug="saved-filter-org",
        )
        bind_tenant(self.organization)
        self._invite(self.employee)
        self._invite(self.peer)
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
        self.salary = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="salary",
            label="Salary",
            field_type=EntityField.FieldType.TEXT,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        seed_default_field_permissions(organization=self.organization, field=self.title)
        seed_default_field_permissions(organization=self.organization, field=self.salary)
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        FieldPermission.objects.filter(
            organization=self.organization,
            role=employee_role,
            field_id=self.salary.id,
        ).update(access=FieldPermission.Access.HIDDEN)
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:saved-filter-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.entity.active_version = self.schema_version
        self.entity.save(update_fields=["active_version", "updated_at"])
        self.own = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data={str(self.title.id): "Paper", str(self.salary.id): "hidden-own"},
            created_by=self.employee,
            updated_by=self.employee,
        )
        self.peer_record = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data={str(self.title.id): "Paper", str(self.salary.id): "hidden-peer"},
            created_by=self.peer,
            updated_by=self.peer,
        )
        other_owner = _activate_user("saved-filter-tenant-b@example.com")
        self.other_owner = other_owner
        self.other_org = provision_organization(
            actor=other_owner,
            name="Saved Filter Other",
            slug="saved-filter-other",
        )
        bind_tenant(self.other_org)
        other_workspace = Workspace.objects.get(organization=self.other_org, is_default=True)
        other_application = Application.objects.create(
            organization=self.other_org,
            workspace=other_workspace,
            name="Requests",
            slug="requests",
        )
        self.other_entity = Entity.objects.create(
            organization=self.other_org,
            application=other_application,
            name="Request",
            alias="request",
        )
        other_title = EntityField.objects.create(
            organization=self.other_org,
            entity=self.other_entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        seed_default_field_permissions(organization=self.other_org, field=other_title)
        other_schema = EntityVersion.objects.create(
            organization=self.other_org,
            entity=self.other_entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:saved-filter-b",
            published_by=other_owner,
            published_at=timezone.now(),
        )
        EntityRecord.objects.create(
            organization=self.other_org,
            entity=self.other_entity,
            schema_version=other_schema,
            data={str(other_title.id): "Paper"},
            created_by=other_owner,
            updated_by=other_owner,
        )
        bind_tenant(self.organization)

    def _invite(self, user: User) -> Membership:
        invitation = issue_invitation(
            actor=self.owner,
            organization=self.organization,
            email=user.email,
            role=Membership.Role.MEMBER,
        )
        membership = accept_invitation(
            actor=user,
            invitation_id=invitation.id,
            raw_token=_token_from_outbox(),
        )
        bind_tenant(self.organization)
        return membership

    def _title_query(self) -> dict:
        return {
            "filter": {
                "op": "eq",
                "left": {"fieldId": str(self.title.id)},
                "right": {"type": "text", "value": "Paper"},
            }
        }

    def test_saved_filter_is_owner_scoped_and_validated(self) -> None:
        saved = create_saved_filter(
            organization=self.organization,
            actor=self.employee,
            entity_id=self.entity.id,
            name="Open paper",
            query=self._title_query(),
        )
        self.assertEqual(saved.format_version, 1)
        self.assertEqual(saved.query["pageSize"], 50)
        listed = list_saved_filters(
            organization=self.organization,
            actor=self.employee,
            entity_id=self.entity.id,
        )
        self.assertEqual([item.id for item in listed], [saved.id])
        self.assertEqual(
            list_saved_filters(
                organization=self.organization,
                actor=self.peer,
                entity_id=self.entity.id,
            ),
            [],
        )
        with self.assertRaises(ValidationError):
            load_saved_filter(
                organization=self.organization,
                actor=self.peer,
                filter_id=saved.id,
            )
        loaded = load_saved_filter(
            organization=self.organization,
            actor=self.employee,
            filter_id=saved.id,
        )
        self.assertEqual(loaded.id, saved.id)
        result = execute_saved_filter(
            organization=self.organization,
            actor=self.employee,
            filter_id=saved.id,
        )
        self.assertEqual(result["total"], 1)
        self.assertEqual(result["items"][0]["id"], str(self.own.id))
        self.assertNotIn(str(self.salary.id), result["items"][0]["data"])
        bind_tenant(self.other_org)
        foreign = SavedFilter(
            organization=self.other_org,
            entity=self.other_entity,
            owner=self.other_owner,
            schema_version=EntityVersion.objects.get(entity=self.other_entity),
            name="Foreign paper",
            query={"pageSize": 50},
        )
        foreign.save()
        bind_tenant(self.organization)
        self.assertEqual(
            list_saved_filters(
                organization=self.organization,
                actor=self.employee,
                entity_id=self.entity.id,
            )[0].id,
            saved.id,
        )
        with self.assertRaises(ValidationError):
            load_saved_filter(
                organization=self.organization,
                actor=self.employee,
                filter_id=foreign.id,
            )
        self.assertFalse(
            SavedFilter.objects.filter(organization=self.organization, pk=foreign.id).exists()
        )

    def test_incompatible_schema_or_invalid_query_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            create_saved_filter(
                organization=self.organization,
                actor=self.employee,
                entity_id=self.entity.id,
                name="Broken",
                query={"offset": 0},
            )
        with self.assertRaises(ValidationError) as hidden:
            create_saved_filter(
                organization=self.organization,
                actor=self.employee,
                entity_id=self.entity.id,
                name="Hidden",
                query={
                    "filter": {
                        "op": "eq",
                        "left": {"fieldId": str(self.salary.id)},
                        "right": {"type": "text", "value": "secret"},
                    }
                },
            )
        self.assertNotIn(str(self.salary.id), str(hidden.exception))
        with self.assertRaises(ValidationError):
            create_saved_filter(
                organization=self.organization,
                actor=self.owner,
                entity_id=self.entity.id,
                name="Owner filter",
                query=self._title_query(),
            )
        saved = create_saved_filter(
            organization=self.organization,
            actor=self.employee,
            entity_id=self.entity.id,
            name="Title filter",
            query=self._title_query(),
        )
        self.title.status = EntityField.Status.ARCHIVED
        self.title.save(update_fields=["status", "updated_at"])
        with self.assertRaises(ValidationError):
            load_saved_filter(
                organization=self.organization,
                actor=self.employee,
                filter_id=saved.id,
            )
        self.assertEqual(SavedFilter.objects.filter(pk=saved.id).count(), 1)

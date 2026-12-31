from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.authorization import authorize
from policy.field_masks import seed_default_field_permissions
from policy.models import FieldPermission, Role
from policy.resolution import AuthorizationTarget
from records.models import EntityRecord
from records.query_services import query_entity_records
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


class QueryPolicyTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.owner = _activate_user("query-policy-owner@example.com")
        self.employee = _activate_user("query-policy-employee@example.com")
        self.other = _activate_user("query-policy-other@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Query Policy Org",
            slug="query-policy-org",
        )
        bind_tenant(self.organization)
        self.employee_membership = self._invite(self.employee)
        self._invite(self.other)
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
            checksum="sha256:query-policy-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.own = self._record(
            self.employee,
            {str(self.title.id): "Paper", str(self.salary.id): "hidden-own"},
        )
        self.foreign_own = self._record(
            self.other,
            {str(self.title.id): "Paper", str(self.salary.id): "hidden-other"},
        )
        self.decision = authorize(
            membership=self.employee_membership,
            action="record.read",
            target=AuthorizationTarget(
                organization_id=self.organization.id,
                entity_id=self.entity.id,
            ),
        )

        other_owner = _activate_user("query-policy-tenant-b@example.com")
        self.other_org = provision_organization(
            actor=other_owner,
            name="Query Policy Other",
            slug="query-policy-other",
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
            checksum="sha256:query-policy-b",
            published_by=other_owner,
            published_at=timezone.now(),
        )
        EntityRecord.objects.create(
            organization=self.other_org,
            entity=other_entity,
            schema_version=other_schema,
            data={"title": "Paper"},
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

    def _record(self, actor: User, data: dict) -> EntityRecord:
        return EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data=data,
            created_by=actor,
            updated_by=actor,
        )

    def _query(self, request: dict) -> dict:
        return query_entity_records(
            organization=self.organization,
            actor=self.employee,
            membership=self.employee_membership,
            decision=self.decision,
            entity_id=self.entity.id,
            request=request,
        )

    def test_query_applies_tenant_and_own_scope_before_filter_and_count(self) -> None:
        result = self._query(
            {
                "filter": {
                    "op": "eq",
                    "left": {"fieldId": str(self.title.id)},
                    "right": {"type": "text", "value": "Paper"},
                }
            }
        )
        self.assertEqual(result["total"], 1)
        self.assertEqual([item["id"] for item in result["items"]], [str(self.own.id)])
        self.assertNotIn(str(self.salary.id), result["items"][0]["data"])
        self.assertEqual(result["items"][0]["data"][str(self.title.id)], "Paper")

    def test_hidden_field_filter_sort_and_select_are_rejected(self) -> None:
        hidden_filter = {
            "filter": {
                "op": "eq",
                "left": {"fieldId": str(self.salary.id)},
                "right": {"type": "text", "value": "hidden-own"},
            }
        }
        with self.assertRaises(ValidationError) as raised:
            self._query(hidden_filter)
        self.assertNotIn(str(self.salary.id), str(raised.exception))
        with self.assertRaises(ValidationError):
            self._query({"sort": [{"fieldId": str(self.salary.id), "direction": "asc"}]})
        with self.assertRaises(ValidationError):
            self._query({"select": [str(self.salary.id)]})

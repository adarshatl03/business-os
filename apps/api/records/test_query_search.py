from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField, EntityFieldOption, EntityVersion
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


class QuerySearchTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.owner = _activate_user("query-search-owner@example.com")
        self.employee = _activate_user("query-search-employee@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Query Search Org",
            slug="query-search-org",
        )
        bind_tenant(self.organization)
        invitation = issue_invitation(
            actor=self.owner,
            organization=self.organization,
            email=self.employee.email,
            role=Membership.Role.MEMBER,
        )
        self.membership = accept_invitation(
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
            searchable=True,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        self.notes = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="notes",
            label="Notes",
            field_type=EntityField.FieldType.TEXT,
            searchable=False,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        self.amount = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="amount",
            label="Amount",
            field_type=EntityField.FieldType.CURRENCY,
            configuration={
                "currency": "INR",
                "precision": 18,
                "scale": 2,
                "minValue": "0.00",
            },
        )
        self.needed_on = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="needed-on",
            label="Needed on",
            field_type=EntityField.FieldType.DATE,
        )
        self.department = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="department",
            label="Department",
            field_type=EntityField.FieldType.DROPDOWN,
        )
        self.operations = EntityFieldOption.objects.create(
            organization=self.organization,
            field=self.department,
            label="Operations",
        )
        self.finance = EntityFieldOption.objects.create(
            organization=self.organization,
            field=self.department,
            label="Finance",
        )
        for field in (self.title, self.notes, self.amount, self.needed_on, self.department):
            seed_default_field_permissions(organization=self.organization, field=field)
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:query-search-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.decision = authorize(
            membership=self.membership,
            action="record.read",
            target=AuthorizationTarget(
                organization_id=self.organization.id,
                entity_id=self.entity.id,
            ),
        )
        self.paper = self._record(
            {
                str(self.title.id): "Copy paper",
                str(self.notes.id): "warehouse note",
                str(self.amount.id): "20.00",
                str(self.needed_on.id): "2027-01-15",
                str(self.department.id): str(self.operations.id),
            }
        )
        self.ink = self._record(
            {
                str(self.title.id): "Ink",
                str(self.notes.id): "Copy paper hidden in notes",
                str(self.amount.id): "5.00",
                str(self.needed_on.id): "2027-02-01",
                str(self.department.id): str(self.finance.id),
            }
        )

    def _record(self, data: dict) -> EntityRecord:
        return EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data=data,
            created_by=self.employee,
            updated_by=self.employee,
        )

    def _query(self, request: dict) -> dict:
        return query_entity_records(
            organization=self.organization,
            actor=self.employee,
            membership=self.membership,
            decision=self.decision,
            entity_id=self.entity.id,
            request=request,
        )

    def test_search_uses_readable_searchable_text_fields_only(self) -> None:
        result = self._query({"search": "paper"})
        self.assertEqual([item["id"] for item in result["items"]], [str(self.paper.id)])
        self.assertEqual(result["total"], 1)

    def test_typed_numeric_date_and_option_filters(self) -> None:
        amount = self._query(
            {
                "filter": {
                    "op": "gte",
                    "left": {"fieldId": str(self.amount.id)},
                    "right": {"type": "currency", "value": "10.00"},
                }
            }
        )
        self.assertEqual([item["id"] for item in amount["items"]], [str(self.paper.id)])
        needed = self._query(
            {
                "filter": {
                    "op": "lt",
                    "left": {"fieldId": str(self.needed_on.id)},
                    "right": {"type": "date", "value": "2027-02-01"},
                }
            }
        )
        self.assertEqual([item["id"] for item in needed["items"]], [str(self.paper.id)])
        department = self._query(
            {
                "filter": {
                    "op": "eq",
                    "left": {"fieldId": str(self.department.id)},
                    "right": {"type": "option", "value": str(self.finance.id)},
                }
            }
        )
        self.assertEqual([item["id"] for item in department["items"]], [str(self.ink.id)])

    def test_hidden_searchable_field_is_not_searched(self) -> None:
        self.title.searchable = False
        self.title.save(update_fields=["searchable", "updated_at"])
        self.notes.searchable = True
        self.notes.save(update_fields=["searchable", "updated_at"])
        employee_role = Role.objects.get(organization=self.organization, key="employee")
        FieldPermission.objects.filter(
            organization=self.organization,
            role=employee_role,
            field_id=self.notes.id,
        ).update(access=FieldPermission.Access.HIDDEN)
        result = self._query({"search": "paper"})
        self.assertEqual(result["items"], [])
        self.assertEqual(result["total"], 0)

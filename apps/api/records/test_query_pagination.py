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


class QueryPaginationTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.owner = _activate_user("query-page-owner@example.com")
        self.employee = _activate_user("query-page-employee@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Query Page Org",
            slug="query-page-org",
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
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        seed_default_field_permissions(organization=self.organization, field=self.title)
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:query-page-1",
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
        self.paper_a = self._record({str(self.title.id): "Paper"})
        self.paper_b = self._record({str(self.title.id): "Paper"})
        self.paper_c = self._record({str(self.title.id): "Paper"})
        self.ink = self._record({str(self.title.id): "Ink"})
        self.missing = self._record({})
        self.null_title = self._record({str(self.title.id): None})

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

    def test_duplicate_sort_values_page_without_skip_or_repeat(self) -> None:
        first = self._query(
            {
                "sort": [{"fieldId": str(self.title.id), "direction": "asc"}],
                "pageSize": 2,
            }
        )
        self.assertTrue(first["hasMore"])
        self.assertIsNotNone(first["nextCursor"])
        second = self._query(
            {
                "sort": [{"fieldId": str(self.title.id), "direction": "asc"}],
                "pageSize": 2,
                "cursor": first["nextCursor"],
            }
        )
        third = self._query(
            {
                "sort": [{"fieldId": str(self.title.id), "direction": "asc"}],
                "pageSize": 2,
                "cursor": second["nextCursor"],
            }
        )
        ids = [item["id"] for item in first["items"] + second["items"] + third["items"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(
            set(ids),
            {
                str(record.id)
                for record in (
                    self.paper_a,
                    self.paper_b,
                    self.paper_c,
                    self.ink,
                    self.missing,
                    self.null_title,
                )
            },
        )
        self.assertFalse(third["hasMore"])
        self.assertIsNone(third["nextCursor"])

    def test_null_and_missing_sort_values_are_last(self) -> None:
        result = self._query(
            {
                "sort": [{"fieldId": str(self.title.id), "direction": "asc"}],
                "pageSize": 10,
            }
        )
        titles = [item["data"].get(str(self.title.id), "__missing__") for item in result["items"]]
        self.assertEqual(titles[:4], ["Ink", "Paper", "Paper", "Paper"])
        self.assertEqual(set(titles[4:]), {None, "__missing__"})

    def test_tampered_or_mismatched_cursor_is_rejected(self) -> None:
        first = self._query(
            {
                "sort": [{"fieldId": str(self.title.id), "direction": "asc"}],
                "pageSize": 2,
            }
        )
        with self.assertRaises(ValidationError):
            self._query(
                {
                    "sort": [{"fieldId": str(self.title.id), "direction": "asc"}],
                    "pageSize": 2,
                    "cursor": first["nextCursor"] + "x",
                }
            )
        with self.assertRaises(ValidationError):
            self._query(
                {
                    "sort": [{"fieldId": str(self.title.id), "direction": "desc"}],
                    "pageSize": 2,
                    "cursor": first["nextCursor"],
                }
            )

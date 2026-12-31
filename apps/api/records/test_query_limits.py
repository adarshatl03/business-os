from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase, override_settings
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.authorization import authorize
from policy.field_masks import seed_default_field_permissions
from policy.resolution import AuthorizationTarget
from records.models import EntityRecord
from records.query_limits import QueryRateLimited, query_statement_timeout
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


class QueryLimitTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.owner = _activate_user("query-limit-owner@example.com")
        self.employee = _activate_user("query-limit-employee@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Query Limit Org",
            slug="query-limit-org",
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
            checksum="sha256:query-limit-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data={str(self.title.id): "Paper"},
            created_by=self.employee,
            updated_by=self.employee,
        )
        self.decision = authorize(
            membership=self.membership,
            action="record.read",
            target=AuthorizationTarget(
                organization_id=self.organization.id,
                entity_id=self.entity.id,
            ),
        )

    def _query(self) -> dict:
        return query_entity_records(
            organization=self.organization,
            actor=self.employee,
            membership=self.membership,
            decision=self.decision,
            entity_id=self.entity.id,
            request={},
        )

    def test_page_size_above_max_rows_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            query_entity_records(
                organization=self.organization,
                actor=self.employee,
                membership=self.membership,
                decision=self.decision,
                entity_id=self.entity.id,
                request={"pageSize": 101},
            )

    @override_settings(QUERY_RATE_LIMIT=1, QUERY_RATE_WINDOW_SECONDS=60)
    def test_query_rate_limit_is_enforced_per_actor(self) -> None:
        self.assertEqual(self._query()["total"], 1)
        with self.assertRaises(QueryRateLimited) as raised:
            self._query()
        self.assertEqual(str(raised.exception), "Rate limit exceeded.")
        self.assertNotIn("SELECT", str(raised.exception))

    @override_settings(QUERY_STATEMENT_TIMEOUT_MS=1)
    def test_statement_timeout_returns_safe_error(self) -> None:
        with self.assertRaises(ValidationError) as raised:
            with query_statement_timeout():
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_sleep(0.05)")
        self.assertEqual(raised.exception.message_dict["query"], ["Query timed out."])
        self.assertNotIn("pg_sleep", str(raised.exception))
        self.assertNotIn("SELECT", str(raised.exception))

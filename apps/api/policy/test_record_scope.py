from django.core import mail
from django.test import TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityVersion
from identity.models import User
from policy.authorization import authorize
from policy.record_scope import apply_record_scope
from policy.resolution import AuthorizationTarget, GrantDecision
from records.models import EntityRecord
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


class RecordScopeQuerysetTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("scope-unit-owner@example.com")
        self.employee = _activate_user("scope-unit-employee@example.com")
        self.other = _activate_user("scope-unit-other@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Scope Unit Org",
            slug="scope-unit-org",
        )
        bind_tenant(self.organization)
        for user in (self.employee, self.other):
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
        application = Application.objects.create(
            organization=self.organization,
            workspace=workspace,
            name="Requests",
            slug="requests",
        )
        entity = Entity.objects.create(
            organization=self.organization,
            application=application,
            name="Request",
            alias="request",
        )
        schema = EntityVersion.objects.create(
            organization=self.organization,
            entity=entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:scope-unit-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.own_record = EntityRecord.objects.create(
            organization=self.organization,
            entity=entity,
            schema_version=schema,
            data={},
            created_by=self.employee,
            updated_by=self.employee,
        )
        self.other_record = EntityRecord.objects.create(
            organization=self.organization,
            entity=entity,
            schema_version=schema,
            data={},
            created_by=self.other,
            updated_by=self.other,
        )

    def test_scope_filters_before_any_later_limit(self) -> None:
        queryset = EntityRecord.objects.filter(
            organization=self.organization,
            deleted_at__isnull=True,
        )
        own = apply_record_scope(
            queryset,
            organization=self.organization,
            actor=self.employee,
            decision=GrantDecision(
                allowed=True,
                reason="allow",
                record_scopes=frozenset({"own"}),
                unrestricted=False,
                field_access=None,
                matched_scope="organization",
            ),
        )
        self.assertEqual(list(own.values_list("id", flat=True)), [self.own_record.id])
        assigned = apply_record_scope(
            queryset,
            organization=self.organization,
            actor=self.employee,
            decision=GrantDecision(
                allowed=True,
                reason="allow",
                record_scopes=frozenset({"assigned"}),
                unrestricted=False,
                field_access=None,
                matched_scope="organization",
            ),
        )
        self.assertEqual(list(assigned), [])
        union = apply_record_scope(
            queryset,
            organization=self.organization,
            actor=self.employee,
            decision=GrantDecision(
                allowed=True,
                reason="allow",
                record_scopes=frozenset({"own", "assigned"}),
                unrestricted=False,
                field_access=None,
                matched_scope="organization",
            ),
        )
        self.assertEqual(list(union.values_list("id", flat=True)), [self.own_record.id])
        all_records = apply_record_scope(
            queryset,
            organization=self.organization,
            actor=self.employee,
            decision=GrantDecision(
                allowed=True,
                reason="allow",
                record_scopes=frozenset({"all"}),
                unrestricted=False,
                field_access=None,
                matched_scope="organization",
            ),
        )
        self.assertEqual(
            set(all_records.values_list("id", flat=True)),
            {self.own_record.id, self.other_record.id},
        )
        team = apply_record_scope(
            queryset,
            organization=self.organization,
            actor=self.employee,
            decision=GrantDecision(
                allowed=True,
                reason="allow",
                record_scopes=frozenset({"team"}),
                unrestricted=False,
                field_access=None,
                matched_scope="organization",
            ),
        )
        self.assertEqual(list(team), [])
        denied = apply_record_scope(
            queryset,
            organization=self.organization,
            actor=self.employee,
            decision=GrantDecision(
                allowed=False,
                reason="default_deny",
                record_scopes=frozenset(),
                unrestricted=False,
                field_access=None,
                matched_scope=None,
            ),
        )
        self.assertEqual(list(denied), [])
        membership = Membership.objects.select_related("organization").get(
            organization=self.organization,
            user=self.employee,
        )
        decision = authorize(
            membership=membership,
            action="record.read",
            target=AuthorizationTarget(organization_id=self.organization.id),
        )
        self.assertEqual(decision.record_scopes, frozenset({"own"}))

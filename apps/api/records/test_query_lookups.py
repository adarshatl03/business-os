from django.core import mail
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from policy.field_masks import seed_default_field_permissions
from records.models import EntityRecord
from records.query_lookups import (
    assemble_query_item_lookups,
    resolve_record_lookup,
    resolve_user_lookup,
    search_record_lookups,
    search_user_lookups,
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


class QueryLookupTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.owner = _activate_user("query-lookup-owner@example.com")
        self.employee = _activate_user("query-lookup-employee@example.com")
        self.peer = _activate_user("query-lookup-peer@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Query Lookup Org",
            slug="query-lookup-org",
        )
        bind_tenant(self.organization)
        self.membership = self._invite(self.employee)
        self.peer_membership = self._invite(self.peer)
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
            name="Vendor",
            alias="vendor",
        )
        self.name = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="name",
            label="Name",
            field_type=EntityField.FieldType.TEXT,
            searchable=True,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        seed_default_field_permissions(organization=self.organization, field=self.name)
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "vendor", "fields": []},
            checksum="sha256:query-lookup-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )
        self.visible = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data={str(self.name.id): "Acme Paper"},
            created_by=self.employee,
            updated_by=self.employee,
        )
        self.hidden_scope = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data={str(self.name.id): "Acme Hidden"},
            created_by=self.peer,
            updated_by=self.peer,
        )
        self.deleted = EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data={str(self.name.id): "Acme Deleted"},
            created_by=self.employee,
            updated_by=self.employee,
            deleted_at=timezone.now(),
        )

        other_owner = _activate_user("query-lookup-other@example.com")
        self.other_org = provision_organization(
            actor=other_owner,
            name="Query Lookup Other",
            slug="query-lookup-other",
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

    def test_user_lookup_search_is_tenant_scoped_and_hides_revoked_members(self) -> None:
        result = search_user_lookups(
            organization=self.organization,
            membership=self.membership,
            search="peer",
        )
        self.assertIsNone(result["nextCursor"])
        self.assertEqual([item["id"] for item in result["items"]], [str(self.peer.id)])
        self.peer_membership.status = Membership.Status.REVOKED
        self.peer_membership.save(update_fields=["status"])
        missing = resolve_user_lookup(organization=self.organization, user_id=self.peer.id)
        self.assertTrue(missing["missing"])
        self.assertIsNone(missing["label"])
        foreign = resolve_user_lookup(
            organization=self.organization,
            user_id=User.objects.get(email="query-lookup-other@example.com").id,
        )
        self.assertTrue(foreign["missing"])

    def test_record_lookup_search_respects_scope_and_deleted_targets(self) -> None:
        result = search_record_lookups(
            organization=self.organization,
            actor=self.employee,
            membership=self.membership,
            entity_id=self.entity.id,
            search="Acme",
        )
        self.assertEqual([item["id"] for item in result["items"]], [str(self.visible.id)])
        self.assertEqual(result["items"][0]["label"], "Acme Paper")
        missing_deleted = resolve_record_lookup(
            organization=self.organization,
            actor=self.employee,
            membership=self.membership,
            record_id=self.deleted.id,
        )
        self.assertTrue(missing_deleted["missing"])
        missing_scope = resolve_record_lookup(
            organization=self.organization,
            actor=self.employee,
            membership=self.membership,
            record_id=self.hidden_scope.id,
        )
        self.assertTrue(missing_scope["missing"])
        self.assertIsNone(missing_scope["label"])

    def test_lookup_search_pages_with_a_cursor_and_rejects_tampering(self) -> None:
        EntityRecord.objects.create(
            organization=self.organization,
            entity=self.entity,
            schema_version=self.schema_version,
            data={str(self.name.id): "Acme Ink"},
            created_by=self.employee,
            updated_by=self.employee,
        )
        first = search_record_lookups(
            organization=self.organization,
            actor=self.employee,
            membership=self.membership,
            entity_id=self.entity.id,
            page_size=1,
        )
        self.assertEqual(len(first["items"]), 1)
        self.assertTrue(first["hasMore"])
        self.assertIsNotNone(first["nextCursor"])
        second = search_record_lookups(
            organization=self.organization,
            actor=self.employee,
            membership=self.membership,
            entity_id=self.entity.id,
            page_size=1,
            cursor=first["nextCursor"],
        )
        self.assertEqual(len(second["items"]), 1)
        self.assertNotEqual(second["items"][0]["id"], first["items"][0]["id"])
        users = search_user_lookups(
            organization=self.organization,
            membership=self.membership,
            page_size=1,
        )
        self.assertEqual(len(users["items"]), 1)
        self.assertTrue(users["hasMore"])
        next_users = search_user_lookups(
            organization=self.organization,
            membership=self.membership,
            page_size=1,
            cursor=users["nextCursor"],
        )
        self.assertEqual(len(next_users["items"]), 1)
        self.assertNotEqual(next_users["items"][0]["id"], users["items"][0]["id"])
        with self.assertRaises(ValidationError):
            search_user_lookups(
                organization=self.organization,
                membership=self.membership,
                page_size=1,
                cursor="not-a-cursor",
            )

    def test_query_item_lookups_hide_missing_and_out_of_scope_labels(self) -> None:
        fields = [
            {"id": "vendor", "type": "lookup"},
            {"id": "owner", "type": "user"},
        ]
        visible = assemble_query_item_lookups(
            organization=self.organization,
            actor=self.employee,
            membership=self.membership,
            data={"vendor": str(self.visible.id), "owner": str(self.employee.id)},
            fields=fields,
        )
        self.assertEqual(visible["vendor"]["label"], "Acme Paper")
        self.assertFalse(visible["vendor"]["missing"])
        self.assertEqual(visible["owner"]["label"], self.employee.email)
        hidden = assemble_query_item_lookups(
            organization=self.organization,
            actor=self.employee,
            membership=self.membership,
            data={"vendor": str(self.hidden_scope.id), "owner": str(self.peer.id)},
            fields=fields,
        )
        self.assertTrue(hidden["vendor"]["missing"])
        self.assertIsNone(hidden["vendor"]["label"])
        self.assertNotIn("Acme Hidden", str(hidden))
        self.peer_membership.status = Membership.Status.REVOKED
        self.peer_membership.save(update_fields=["status"])
        revoked = assemble_query_item_lookups(
            organization=self.organization,
            actor=self.employee,
            membership=self.membership,
            data={"owner": str(self.peer.id)},
            fields=fields,
        )
        self.assertTrue(revoked["owner"]["missing"])
        self.assertIsNone(revoked["owner"]["label"])

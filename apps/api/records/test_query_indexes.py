from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity, EntityField, EntityVersion
from identity.models import User
from records.models import EntityRecord
from records.query_indexes import field_query_index_names, sync_field_query_indexes
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


def _index_exists(name: str) -> bool:
    with connection.cursor() as cursor:
        cursor.execute("SELECT to_regclass(%s)", [f"public.{name}"])
        return cursor.fetchone()[0] is not None


class QueryIndexTests(TestCase):
    def setUp(self) -> None:
        cache.clear()
        self.owner = _activate_user("query-index-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Query Index Org",
            slug="query-index-org",
        )
        bind_tenant(self.organization)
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
        self.schema_version = EntityVersion.objects.create(
            organization=self.organization,
            entity=self.entity,
            sequence=1,
            schema={"alias": "request", "fields": []},
            checksum="sha256:query-index-1",
            published_by=self.owner,
            published_at=timezone.now(),
        )

    def test_own_scope_index_exists(self) -> None:
        self.assertTrue(_index_exists("records_own_active_idx"))

    def test_indexed_fields_create_and_drop_justified_indexes(self) -> None:
        title = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            indexed=True,
            searchable=True,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        sync_field_query_indexes(title)
        names = field_query_index_names(title.id)
        self.assertTrue(_index_exists(names["eq"]))
        self.assertTrue(_index_exists(names["text"]))
        self.assertTrue(_index_exists(names["trgm"]))
        amount = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="amount",
            label="Amount",
            field_type=EntityField.FieldType.CURRENCY,
            indexed=True,
            configuration={"currency": "INR", "precision": 18, "scale": 2},
        )
        sync_field_query_indexes(amount)
        amount_names = field_query_index_names(amount.id)
        self.assertTrue(_index_exists(amount_names["eq"]))
        self.assertTrue(_index_exists(amount_names["numeric"]))
        title.indexed = False
        title.save(update_fields=["indexed", "updated_at"])
        sync_field_query_indexes(title)
        self.assertFalse(_index_exists(names["eq"]))
        self.assertFalse(_index_exists(names["text"]))
        self.assertFalse(_index_exists(names["trgm"]))
        amount.status = EntityField.Status.ARCHIVED
        amount.save(update_fields=["status", "updated_at"])
        sync_field_query_indexes(amount)
        self.assertFalse(_index_exists(amount_names["eq"]))
        self.assertFalse(_index_exists(amount_names["numeric"]))

    def test_unindexed_field_has_no_expression_index(self) -> None:
        notes = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="notes",
            label="Notes",
            field_type=EntityField.FieldType.TEXT,
            indexed=False,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        sync_field_query_indexes(notes)
        names = field_query_index_names(notes.id)
        self.assertFalse(_index_exists(names["eq"]))
        self.assertFalse(_index_exists(names["text"]))

    def test_indexed_title_equality_plan_can_use_expression_index(self) -> None:
        title = EntityField.objects.create(
            organization=self.organization,
            entity=self.entity,
            alias="title",
            label="Title",
            field_type=EntityField.FieldType.TEXT,
            indexed=True,
            configuration={"minLength": 0, "maxLength": 200, "trim": True},
        )
        sync_field_query_indexes(title)
        records = []
        for index in range(200):
            records.append(
                EntityRecord(
                    organization=self.organization,
                    entity=self.entity,
                    schema_version=self.schema_version,
                    data={str(title.id): f"Title {index % 20}"},
                    created_by=self.owner,
                    updated_by=self.owner,
                )
            )
        EntityRecord.objects.bulk_create(records)
        names = field_query_index_names(title.id)
        with connection.cursor() as cursor:
            cursor.execute("SET LOCAL enable_seqscan = off")
            cursor.execute(
                """
                EXPLAIN
                SELECT id
                FROM records_entityrecord
                WHERE organization_id = %s
                  AND entity_id = %s
                  AND deleted_at IS NULL
                  AND (data -> %s) = %s::jsonb
                """,
                [
                    str(self.organization.id),
                    str(self.entity.id),
                    str(title.id),
                    '"Title 7"',
                ],
            )
            plan = "\n".join(row[0] for row in cursor.fetchall())
        self.assertTrue(names["eq"] in plan or names["text"] in plan)
        self.assertIn("Index Scan", plan)

from uuid import uuid4

import psycopg
from django.core.exceptions import ValidationError
from django.db import connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from applications.models import Application
from entities.models import Entity
from forms.models import FormVersion
from forms.services import create_form, freeze_form_version
from identity.models import User
from tenancy.db_roles import RUNTIME_ROLE, grant_runtime_on_current_database, runtime_connect
from tenancy.models import Workspace
from tenancy.services import provision_organization
from tenancy.testing import bind_tenant


def _activate_user(email: str) -> User:
    user = User.objects.create_user(email, "synthetic-pass-1")
    user.email_verified_at = timezone.now()
    user.state = User.State.ACTIVE
    user.save()
    return user


def _empty_definition(*, name: str = "Purchase request") -> dict:
    return {
        "formatVersion": 1,
        "name": name,
        "modes": ["create", "edit", "view"],
        "layout": [],
    }


class FormModelTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("form-model-owner@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Form Model Org",
            slug="form-model-org",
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

    def test_create_form_generates_stable_id_and_unique_alias(self) -> None:
        form = create_form(
            organization=self.organization,
            entity=self.entity,
            name="Purchase request",
            alias="purchase-request",
            definition=_empty_definition(),
        )
        original_id = form.id
        form.name = "Request form"
        form.draft_definition = {
            **form.draft_definition,
            "name": "Request form",
        }
        form.save()
        form.refresh_from_db()
        self.assertEqual(form.id, original_id)
        with self.assertRaises(ValidationError):
            create_form(
                organization=self.organization,
                entity=self.entity,
                name="Other",
                alias="purchase-request",
                definition=_empty_definition(name="Other"),
            )


class FormRlsTests(TransactionTestCase):
    def setUp(self) -> None:
        grant_runtime_on_current_database()
        self.owner_a = _activate_user("form-rls-a@example.com")
        self.owner_b = _activate_user("form-rls-b@example.com")
        with transaction.atomic():
            self.org_a = provision_organization(
                actor=self.owner_a,
                name="Form Tenant A",
                slug="form-rls-a",
            )
            bind_tenant(self.org_a)
            workspace_a = Workspace.objects.get(organization=self.org_a, is_default=True)
            application_a = Application.objects.create(
                organization=self.org_a,
                workspace=workspace_a,
                name="Requests",
                slug="requests",
            )
            self.entity_a = Entity.objects.create(
                organization=self.org_a,
                application=application_a,
                name="Request",
                alias="request",
            )
            self.form_a = create_form(
                organization=self.org_a,
                entity=self.entity_a,
                name="Purchase request",
                alias="purchase-request",
                definition=_empty_definition(),
            )
            freeze_form_version(
                actor=self.owner_a,
                organization=self.org_a,
                form=self.form_a,
            )
        with transaction.atomic():
            self.org_b = provision_organization(
                actor=self.owner_b,
                name="Form Tenant B",
                slug="form-rls-b",
            )
            bind_tenant(self.org_b)
            workspace_b = Workspace.objects.get(organization=self.org_b, is_default=True)
            application_b = Application.objects.create(
                organization=self.org_b,
                workspace=workspace_b,
                name="Requests",
                slug="requests",
            )
            entity_b = Entity.objects.create(
                organization=self.org_b,
                application=application_b,
                name="Request",
                alias="request",
            )
            create_form(
                organization=self.org_b,
                entity=entity_b,
                name="Purchase request",
                alias="purchase-request",
                definition=_empty_definition(),
            )

    def test_runtime_role_hides_foreign_forms(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT count(*) FROM forms_form")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                cursor.execute("SELECT DISTINCT organization_id FROM forms_form")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {self.org_a.id})
                cursor.execute("SELECT DISTINCT organization_id FROM forms_formversion")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {self.org_a.id})
                cursor.execute(
                    "SELECT id FROM forms_form WHERE organization_id = %s",
                    [str(self.org_b.id)],
                )
                self.assertEqual(cursor.fetchall(), [])
                conn.rollback()

    def test_runtime_role_cannot_update_published_form_versions(self) -> None:
        with transaction.atomic():
            bind_tenant(self.org_a)
            version = FormVersion.objects.get(form=self.form_a)
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                with self.assertRaises(psycopg.Error):
                    cursor.execute(
                        "UPDATE forms_formversion SET checksum = %s WHERE id = %s",
                        ["sha256:mutated", str(version.id)],
                    )
                conn.rollback()

    def test_runtime_tables_force_rls_and_are_not_owned_by_runtime_role(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    c.relname,
                    c.relrowsecurity,
                    c.relforcerowsecurity,
                    pg_get_userbyid(c.relowner)
                FROM pg_class c
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public'
                  AND c.relname = ANY(%s)
                ORDER BY c.relname
                """,
                [["forms_form", "forms_formversion"]],
            )
            rows = cursor.fetchall()
        self.assertEqual(len(rows), 2)
        for _name, enabled, forced, owner in rows:
            self.assertTrue(enabled)
            self.assertTrue(forced)
            self.assertNotEqual(owner, RUNTIME_ROLE)

    def test_guessed_foreign_form_id_is_hidden(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                cursor.execute("SELECT id FROM forms_form WHERE id = %s", [str(uuid4())])
                self.assertEqual(cursor.fetchall(), [])
                conn.rollback()

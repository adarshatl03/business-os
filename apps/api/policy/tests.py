from uuid import uuid4

from django.core import mail
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.utils import timezone

from identity.models import User
from policy.catalog import DEFAULT_POLICIES, SYSTEM_ROLES
from policy.models import FieldPermission, PermissionPolicy, Role, RoleAssignment
from policy.seeding import seed_system_roles, sync_membership_role_assignment
from tenancy.db_roles import RUNTIME_ROLE, runtime_connect
from tenancy.models import Membership
from tenancy.services import (
    accept_invitation,
    assign_membership_role,
    issue_invitation,
    provision_organization,
    transfer_ownership,
)
from tenancy.testing import bind_tenant, create_organization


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


class PolicySeedTests(TestCase):
    def setUp(self) -> None:
        self.owner = _activate_user("policy-owner@example.com")
        self.member = _activate_user("policy-member@example.com")
        self.organization = provision_organization(
            actor=self.owner,
            name="Policy Org",
            slug="policy-org",
        )
        bind_tenant(self.organization)

    def test_provision_seeds_system_roles_policies_and_owner_assignment(self) -> None:
        keys = set(
            Role.objects.filter(organization=self.organization).values_list("key", flat=True)
        )
        self.assertEqual(keys, {item["key"] for item in SYSTEM_ROLES})
        self.assertEqual(
            PermissionPolicy.objects.filter(organization=self.organization).count(),
            len(DEFAULT_POLICIES),
        )
        owner_membership = Membership.objects.get(
            organization=self.organization,
            user=self.owner,
        )
        assignment_keys = set(
            RoleAssignment.objects.filter(membership=owner_membership).values_list(
                "role__key",
                flat=True,
            )
        )
        self.assertEqual(assignment_keys, {"owner"})
        self.assertFalse(
            PermissionPolicy.objects.filter(
                organization=self.organization,
                role__key="owner",
                action="record.read",
            ).exists()
        )
        self.assertFalse(
            PermissionPolicy.objects.filter(
                organization=self.organization,
                role__key="builder",
                action__startswith="record.",
            ).exists()
        )

    def test_invitation_accept_assigns_employee_role(self) -> None:
        invitation = issue_invitation(
            actor=self.owner,
            organization=self.organization,
            email=self.member.email,
            role=Membership.Role.MEMBER,
        )
        membership = accept_invitation(
            actor=self.member,
            invitation_id=invitation.id,
            raw_token=_token_from_outbox(),
        )
        bind_tenant(self.organization)
        assignment_keys = set(
            RoleAssignment.objects.filter(membership=membership).values_list("role__key", flat=True)
        )
        self.assertEqual(assignment_keys, {"employee"})

    def test_owner_transfer_resyncs_system_role_assignments(self) -> None:
        invitation = issue_invitation(
            actor=self.owner,
            organization=self.organization,
            email=self.member.email,
            role=Membership.Role.MEMBER,
        )
        membership = accept_invitation(
            actor=self.member,
            invitation_id=invitation.id,
            raw_token=_token_from_outbox(),
        )
        transfer_ownership(
            actor=self.owner,
            organization=self.organization,
            membership_id=membership.id,
            password="synthetic-pass-1",
        )
        bind_tenant(self.organization)
        previous_owner = Membership.objects.get(organization=self.organization, user=self.owner)
        new_owner = Membership.objects.get(organization=self.organization, user=self.member)
        self.assertEqual(
            set(
                RoleAssignment.objects.filter(membership=previous_owner).values_list(
                    "role__key",
                    flat=True,
                )
            ),
            {"employee"},
        )
        self.assertEqual(
            set(
                RoleAssignment.objects.filter(membership=new_owner).values_list(
                    "role__key",
                    flat=True,
                )
            ),
            {"owner"},
        )

    def test_duplicate_role_key_and_field_permission_are_rejected(self) -> None:
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Role.objects.create(
                    organization=self.organization,
                    key="owner",
                    name="Duplicate owner",
                    is_system=False,
                )
        employee = Role.objects.get(organization=self.organization, key="employee")
        field_id = uuid4()
        FieldPermission.objects.create(
            organization=self.organization,
            role=employee,
            field_id=field_id,
            access=FieldPermission.Access.READ,
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                FieldPermission.objects.create(
                    organization=self.organization,
                    role=employee,
                    field_id=field_id,
                    access=FieldPermission.Access.HIDDEN,
                )


class PolicyIsolationTests(TransactionTestCase):
    def setUp(self) -> None:
        self.owner_a = _activate_user("policy-a@example.com")
        self.owner_b = _activate_user("policy-b@example.com")
        self.org_a = provision_organization(
            actor=self.owner_a,
            name="Shared Label",
            slug="policy-tenant-a",
        )
        self.org_b = provision_organization(
            actor=self.owner_b,
            name="Shared Label",
            slug="policy-tenant-b",
        )

    def test_runtime_role_isolates_policy_rows_by_tenant(self) -> None:
        with runtime_connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute("BEGIN")
                cursor.execute("SELECT count(*) FROM policy_role")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute("SELECT set_config('app.tenant_id', %s, true)", [str(self.org_a.id)])
                cursor.execute("SELECT DISTINCT organization_id FROM policy_role")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {self.org_a.id})
                cursor.execute("SELECT DISTINCT organization_id FROM policy_permissionpolicy")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {self.org_a.id})
                cursor.execute("SELECT DISTINCT organization_id FROM policy_roleassignment")
                self.assertEqual({row[0] for row in cursor.fetchall()}, {self.org_a.id})
                cursor.execute("SELECT count(*) FROM policy_supportgrant")
                self.assertEqual(cursor.fetchone()[0], 0)
                cursor.execute(
                    "SELECT id FROM policy_role WHERE organization_id = %s",
                    [str(self.org_b.id)],
                )
                self.assertEqual(cursor.fetchall(), [])
                conn.rollback()

    def test_cannot_assign_foreign_tenant_role(self) -> None:
        with transaction.atomic():
            bind_tenant(self.org_a)
            membership_a = Membership.objects.get(organization=self.org_a, user=self.owner_a)
        with transaction.atomic():
            bind_tenant(self.org_b)
            role_b = Role.objects.get(organization=self.org_b, key="auditor")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                bind_tenant(self.org_a)
                RoleAssignment.objects.create(
                    organization=self.org_a,
                    membership=membership_a,
                    role=role_b,
                )

    def test_runtime_role_cannot_bypass_policy_rls(self) -> None:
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
                [
                    [
                        "policy_fieldpermission",
                        "policy_permissionpolicy",
                        "policy_role",
                        "policy_roleassignment",
                        "policy_supportgrant",
                    ]
                ],
            )
            rows = cursor.fetchall()
        self.assertEqual(len(rows), 5)
        for _name, enabled, forced, owner in rows:
            self.assertTrue(enabled)
            self.assertTrue(forced)
            self.assertNotEqual(owner, RUNTIME_ROLE)


class PolicyHelperTests(TestCase):
    def test_seed_and_sync_are_idempotent_for_direct_organization_rows(self) -> None:
        owner = _activate_user("policy-direct@example.com")
        organization = create_organization(slug="policy-direct", name="Direct")
        membership = Membership.objects.create(
            organization=organization,
            user=owner,
            role=Membership.Role.OWNER,
            status=Membership.Status.ACTIVE,
        )
        seed_system_roles(organization=organization)
        seed_system_roles(organization=organization)
        sync_membership_role_assignment(membership=membership)
        sync_membership_role_assignment(membership=membership)
        self.assertEqual(Role.objects.filter(organization=organization).count(), 5)
        self.assertEqual(
            RoleAssignment.objects.filter(membership=membership, role__key="owner").count(),
            1,
        )

    def test_assign_membership_role_promotes_owner_policy_assignment(self) -> None:
        owner = _activate_user("policy-promote-owner@example.com")
        member = _activate_user("policy-promote-member@example.com")
        organization = provision_organization(
            actor=owner,
            name="Promote Org",
            slug="policy-promote",
        )
        invitation = issue_invitation(
            actor=owner,
            organization=organization,
            email=member.email,
            role=Membership.Role.MEMBER,
        )
        membership = accept_invitation(
            actor=member,
            invitation_id=invitation.id,
            raw_token=_token_from_outbox(),
        )
        assign_membership_role(
            organization=organization,
            membership_id=membership.id,
            role=Membership.Role.OWNER,
        )
        bind_tenant(organization)
        self.assertEqual(
            set(
                RoleAssignment.objects.filter(membership=membership).values_list(
                    "role__key",
                    flat=True,
                )
            ),
            {"owner"},
        )

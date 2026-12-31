from django.db import migrations

from policy.catalog import DEFAULT_POLICIES, SYSTEM_ROLES

COMPOSITE_FKS = """
ALTER TABLE policy_roleassignment
    ADD CONSTRAINT policy_assignment_membership_same_tenant
    FOREIGN KEY (organization_id, membership_id)
    REFERENCES tenancy_membership (organization_id, id);

ALTER TABLE policy_roleassignment
    ADD CONSTRAINT policy_assignment_role_same_tenant
    FOREIGN KEY (organization_id, role_id)
    REFERENCES policy_role (organization_id, id);

ALTER TABLE policy_permissionpolicy
    ADD CONSTRAINT policy_permission_role_same_tenant
    FOREIGN KEY (organization_id, role_id)
    REFERENCES policy_role (organization_id, id);

ALTER TABLE policy_fieldpermission
    ADD CONSTRAINT policy_field_role_same_tenant
    FOREIGN KEY (organization_id, role_id)
    REFERENCES policy_role (organization_id, id);
"""

DROP_COMPOSITE_FKS = """
ALTER TABLE policy_fieldpermission DROP CONSTRAINT IF EXISTS policy_field_role_same_tenant;
ALTER TABLE policy_permissionpolicy DROP CONSTRAINT IF EXISTS policy_permission_role_same_tenant;
ALTER TABLE policy_roleassignment DROP CONSTRAINT IF EXISTS policy_assignment_role_same_tenant;
ALTER TABLE policy_roleassignment
    DROP CONSTRAINT IF EXISTS policy_assignment_membership_same_tenant;
"""

FORWARD = """
ALTER TABLE policy_role ENABLE ROW LEVEL SECURITY;
ALTER TABLE policy_role FORCE ROW LEVEL SECURITY;
ALTER TABLE policy_roleassignment ENABLE ROW LEVEL SECURITY;
ALTER TABLE policy_roleassignment FORCE ROW LEVEL SECURITY;
ALTER TABLE policy_permissionpolicy ENABLE ROW LEVEL SECURITY;
ALTER TABLE policy_permissionpolicy FORCE ROW LEVEL SECURITY;
ALTER TABLE policy_fieldpermission ENABLE ROW LEVEL SECURITY;
ALTER TABLE policy_fieldpermission FORCE ROW LEVEL SECURITY;

CREATE POLICY policy_role_tenant ON policy_role
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

CREATE POLICY policy_roleassignment_tenant ON policy_roleassignment
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

CREATE POLICY policy_permissionpolicy_tenant ON policy_permissionpolicy
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

CREATE POLICY policy_fieldpermission_tenant ON policy_fieldpermission
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS policy_fieldpermission_tenant ON policy_fieldpermission;
DROP POLICY IF EXISTS policy_permissionpolicy_tenant ON policy_permissionpolicy;
DROP POLICY IF EXISTS policy_roleassignment_tenant ON policy_roleassignment;
DROP POLICY IF EXISTS policy_role_tenant ON policy_role;
ALTER TABLE policy_fieldpermission NO FORCE ROW LEVEL SECURITY;
ALTER TABLE policy_fieldpermission DISABLE ROW LEVEL SECURITY;
ALTER TABLE policy_permissionpolicy NO FORCE ROW LEVEL SECURITY;
ALTER TABLE policy_permissionpolicy DISABLE ROW LEVEL SECURITY;
ALTER TABLE policy_roleassignment NO FORCE ROW LEVEL SECURITY;
ALTER TABLE policy_roleassignment DISABLE ROW LEVEL SECURITY;
ALTER TABLE policy_role NO FORCE ROW LEVEL SECURITY;
ALTER TABLE policy_role DISABLE ROW LEVEL SECURITY;
"""


def seed_existing_organizations(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    Organization = apps.get_model("tenancy", "Organization")
    Membership = apps.get_model("tenancy", "Membership")
    Role = apps.get_model("policy", "Role")
    RoleAssignment = apps.get_model("policy", "RoleAssignment")
    PermissionPolicy = apps.get_model("policy", "PermissionPolicy")

    for organization in Organization.objects.all():
        roles = {}
        for item in SYSTEM_ROLES:
            role, _created = Role.objects.get_or_create(
                organization=organization,
                key=item["key"],
                defaults={"name": item["name"], "is_system": True},
            )
            roles[role.key] = role
        for item in DEFAULT_POLICIES:
            PermissionPolicy.objects.get_or_create(
                organization=organization,
                role=roles[item["role_key"]],
                scope_type=item["scope_type"],
                scope_id=None,
                action=item["action"],
                effect=item["effect"],
                defaults={"predicate": item["predicate"]},
            )
        for membership in Membership.objects.filter(
            organization=organization,
            status="active",
        ):
            desired_key = "owner" if membership.role == "owner" else "employee"
            RoleAssignment.objects.get_or_create(
                organization=organization,
                membership=membership,
                role=roles[desired_key],
            )


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("policy", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(seed_existing_organizations, migrations.RunPython.noop),
        migrations.RunSQL(COMPOSITE_FKS, DROP_COMPOSITE_FKS),
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

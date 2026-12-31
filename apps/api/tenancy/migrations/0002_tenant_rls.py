from django.db import migrations

FORWARD = """
ALTER TABLE tenancy_organization ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenancy_organization FORCE ROW LEVEL SECURITY;
ALTER TABLE tenancy_workspace ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenancy_workspace FORCE ROW LEVEL SECURITY;
ALTER TABLE tenancy_membership ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenancy_membership FORCE ROW LEVEL SECURITY;
ALTER TABLE tenancy_invitation ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenancy_invitation FORCE ROW LEVEL SECURITY;

CREATE POLICY tenancy_organization_select ON tenancy_organization
    FOR SELECT
    USING (
        id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
        OR EXISTS (
            SELECT 1
            FROM tenancy_membership membership
            WHERE membership.organization_id = tenancy_organization.id
              AND membership.user_id = NULLIF(current_setting('app.user_id', true), '')::uuid
              AND membership.status = 'active'
        )
    );

CREATE POLICY tenancy_organization_insert ON tenancy_organization
    FOR INSERT
    WITH CHECK (
        id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
    );

CREATE POLICY tenancy_organization_update ON tenancy_organization
    FOR UPDATE
    USING (id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

CREATE POLICY tenancy_organization_delete ON tenancy_organization
    FOR DELETE
    USING (id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

CREATE POLICY tenancy_membership_select ON tenancy_membership
    FOR SELECT
    USING (
        organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
        OR user_id = NULLIF(current_setting('app.user_id', true), '')::uuid
    );

CREATE POLICY tenancy_membership_insert ON tenancy_membership
    FOR INSERT
    WITH CHECK (
        organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
    );

CREATE POLICY tenancy_membership_update ON tenancy_membership
    FOR UPDATE
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

CREATE POLICY tenancy_membership_delete ON tenancy_membership
    FOR DELETE
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

CREATE POLICY tenancy_workspace_tenant ON tenancy_workspace
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

CREATE POLICY tenancy_invitation_tenant ON tenancy_invitation
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS tenancy_invitation_tenant ON tenancy_invitation;
DROP POLICY IF EXISTS tenancy_workspace_tenant ON tenancy_workspace;
DROP POLICY IF EXISTS tenancy_membership_delete ON tenancy_membership;
DROP POLICY IF EXISTS tenancy_membership_update ON tenancy_membership;
DROP POLICY IF EXISTS tenancy_membership_insert ON tenancy_membership;
DROP POLICY IF EXISTS tenancy_membership_select ON tenancy_membership;
DROP POLICY IF EXISTS tenancy_organization_delete ON tenancy_organization;
DROP POLICY IF EXISTS tenancy_organization_update ON tenancy_organization;
DROP POLICY IF EXISTS tenancy_organization_insert ON tenancy_organization;
DROP POLICY IF EXISTS tenancy_organization_select ON tenancy_organization;
ALTER TABLE tenancy_invitation NO FORCE ROW LEVEL SECURITY;
ALTER TABLE tenancy_invitation DISABLE ROW LEVEL SECURITY;
ALTER TABLE tenancy_membership NO FORCE ROW LEVEL SECURITY;
ALTER TABLE tenancy_membership DISABLE ROW LEVEL SECURITY;
ALTER TABLE tenancy_workspace NO FORCE ROW LEVEL SECURITY;
ALTER TABLE tenancy_workspace DISABLE ROW LEVEL SECURITY;
ALTER TABLE tenancy_organization NO FORCE ROW LEVEL SECURITY;
ALTER TABLE tenancy_organization DISABLE ROW LEVEL SECURITY;
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("tenancy", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

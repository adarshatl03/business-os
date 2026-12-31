from django.db import migrations

COMPOSITE_FKS = """
ALTER TABLE applications_application
    ADD CONSTRAINT applications_app_workspace_same_tenant
    FOREIGN KEY (organization_id, workspace_id)
    REFERENCES tenancy_workspace (organization_id, id);

ALTER TABLE applications_applicationversion
    ADD CONSTRAINT applications_version_app_same_tenant
    FOREIGN KEY (organization_id, application_id)
    REFERENCES applications_application (organization_id, id);

ALTER TABLE applications_navigationitem
    ADD CONSTRAINT applications_nav_app_same_tenant
    FOREIGN KEY (organization_id, application_id)
    REFERENCES applications_application (organization_id, id);

ALTER TABLE applications_application
    ADD CONSTRAINT applications_app_active_version_same_app
    FOREIGN KEY (organization_id, id, active_version_id)
    REFERENCES applications_applicationversion (organization_id, application_id, id);
"""

DROP_COMPOSITE_FKS = """
ALTER TABLE applications_application
    DROP CONSTRAINT IF EXISTS applications_app_active_version_same_app;
ALTER TABLE applications_navigationitem
    DROP CONSTRAINT IF EXISTS applications_nav_app_same_tenant;
ALTER TABLE applications_applicationversion
    DROP CONSTRAINT IF EXISTS applications_version_app_same_tenant;
ALTER TABLE applications_application
    DROP CONSTRAINT IF EXISTS applications_app_workspace_same_tenant;
"""

FORWARD = """
ALTER TABLE applications_application ENABLE ROW LEVEL SECURITY;
ALTER TABLE applications_application FORCE ROW LEVEL SECURITY;
ALTER TABLE applications_applicationversion ENABLE ROW LEVEL SECURITY;
ALTER TABLE applications_applicationversion FORCE ROW LEVEL SECURITY;
ALTER TABLE applications_navigationitem ENABLE ROW LEVEL SECURITY;
ALTER TABLE applications_navigationitem FORCE ROW LEVEL SECURITY;

CREATE POLICY applications_application_tenant ON applications_application
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

CREATE POLICY applications_applicationversion_tenant ON applications_applicationversion
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

CREATE POLICY applications_navigationitem_tenant ON applications_navigationitem
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS applications_navigationitem_tenant ON applications_navigationitem;
DROP POLICY IF EXISTS applications_applicationversion_tenant ON applications_applicationversion;
DROP POLICY IF EXISTS applications_application_tenant ON applications_application;
ALTER TABLE applications_navigationitem NO FORCE ROW LEVEL SECURITY;
ALTER TABLE applications_navigationitem DISABLE ROW LEVEL SECURITY;
ALTER TABLE applications_applicationversion NO FORCE ROW LEVEL SECURITY;
ALTER TABLE applications_applicationversion DISABLE ROW LEVEL SECURITY;
ALTER TABLE applications_application NO FORCE ROW LEVEL SECURITY;
ALTER TABLE applications_application DISABLE ROW LEVEL SECURITY;
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("applications", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(COMPOSITE_FKS, DROP_COMPOSITE_FKS),
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

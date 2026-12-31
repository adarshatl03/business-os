from django.db import migrations

COMPOSITE_FKS = """
ALTER TABLE applications_schemamigrationpreview
    ADD CONSTRAINT applications_migpreview_app_same_tenant
    FOREIGN KEY (organization_id, application_id)
    REFERENCES applications_application (organization_id, id);
"""

DROP_COMPOSITE_FKS = """
ALTER TABLE applications_schemamigrationpreview
    DROP CONSTRAINT IF EXISTS applications_migpreview_app_same_tenant;
"""

FORWARD = """
ALTER TABLE applications_schemamigrationpreview ENABLE ROW LEVEL SECURITY;
ALTER TABLE applications_schemamigrationpreview FORCE ROW LEVEL SECURITY;

CREATE POLICY applications_schemamigrationpreview_tenant
    ON applications_schemamigrationpreview
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS applications_schemamigrationpreview_tenant
    ON applications_schemamigrationpreview;
ALTER TABLE applications_schemamigrationpreview NO FORCE ROW LEVEL SECURITY;
ALTER TABLE applications_schemamigrationpreview DISABLE ROW LEVEL SECURITY;
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("applications", "0004_schema_migration_preview"),
    ]

    operations = [
        migrations.RunSQL(COMPOSITE_FKS, DROP_COMPOSITE_FKS),
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

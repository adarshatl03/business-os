from django.db import migrations

COMPOSITE_FKS = """
ALTER TABLE applications_schemamigrationrun
    ADD CONSTRAINT applications_migrun_app_same_tenant
    FOREIGN KEY (organization_id, application_id)
    REFERENCES applications_application (organization_id, id);
ALTER TABLE applications_schemamigrationrun
    ADD CONSTRAINT applications_migrun_preview_same_tenant
    FOREIGN KEY (organization_id, preview_id)
    REFERENCES applications_schemamigrationpreview (organization_id, id);
"""

DROP_COMPOSITE_FKS = """
ALTER TABLE applications_schemamigrationrun
    DROP CONSTRAINT IF EXISTS applications_migrun_preview_same_tenant;
ALTER TABLE applications_schemamigrationrun
    DROP CONSTRAINT IF EXISTS applications_migrun_app_same_tenant;
"""

FORWARD = """
ALTER TABLE applications_schemamigrationrun ENABLE ROW LEVEL SECURITY;
ALTER TABLE applications_schemamigrationrun FORCE ROW LEVEL SECURITY;

CREATE POLICY applications_schemamigrationrun_tenant
    ON applications_schemamigrationrun
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS applications_schemamigrationrun_tenant
    ON applications_schemamigrationrun;
ALTER TABLE applications_schemamigrationrun NO FORCE ROW LEVEL SECURITY;
ALTER TABLE applications_schemamigrationrun DISABLE ROW LEVEL SECURITY;
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("applications", "0006_schema_migration_run"),
    ]

    operations = [
        migrations.RunSQL(COMPOSITE_FKS, DROP_COMPOSITE_FKS),
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

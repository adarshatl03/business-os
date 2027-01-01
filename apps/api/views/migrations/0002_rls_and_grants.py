from django.db import migrations

COMPOSITE_FKS = """
ALTER TABLE views_view
    ADD CONSTRAINT views_view_app_same_tenant
    FOREIGN KEY (organization_id, application_id)
    REFERENCES applications_application (organization_id, id);

ALTER TABLE views_view
    ADD CONSTRAINT views_view_entity_same_tenant
    FOREIGN KEY (organization_id, application_id, entity_id)
    REFERENCES entities_entity (organization_id, application_id, id);

ALTER TABLE views_viewversion
    ADD CONSTRAINT views_version_view_same_tenant
    FOREIGN KEY (organization_id, view_id)
    REFERENCES views_view (organization_id, id);

ALTER TABLE views_view
    ADD CONSTRAINT views_view_active_version_same_view
    FOREIGN KEY (organization_id, id, active_version_id)
    REFERENCES views_viewversion (organization_id, view_id, id);
"""

DROP_COMPOSITE_FKS = """
ALTER TABLE views_view
    DROP CONSTRAINT IF EXISTS views_view_active_version_same_view;
ALTER TABLE views_viewversion
    DROP CONSTRAINT IF EXISTS views_version_view_same_tenant;
ALTER TABLE views_view
    DROP CONSTRAINT IF EXISTS views_view_entity_same_tenant;
ALTER TABLE views_view
    DROP CONSTRAINT IF EXISTS views_view_app_same_tenant;
"""

FORWARD = """
ALTER TABLE views_view ENABLE ROW LEVEL SECURITY;
ALTER TABLE views_view FORCE ROW LEVEL SECURITY;
ALTER TABLE views_viewversion ENABLE ROW LEVEL SECURITY;
ALTER TABLE views_viewversion FORCE ROW LEVEL SECURITY;

CREATE POLICY views_view_tenant ON views_view
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

CREATE POLICY views_viewversion_tenant ON views_viewversion
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS views_viewversion_tenant ON views_viewversion;
DROP POLICY IF EXISTS views_view_tenant ON views_view;
ALTER TABLE views_viewversion NO FORCE ROW LEVEL SECURITY;
ALTER TABLE views_viewversion DISABLE ROW LEVEL SECURITY;
ALTER TABLE views_view NO FORCE ROW LEVEL SECURITY;
ALTER TABLE views_view DISABLE ROW LEVEL SECURITY;
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("views", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(COMPOSITE_FKS, DROP_COMPOSITE_FKS),
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

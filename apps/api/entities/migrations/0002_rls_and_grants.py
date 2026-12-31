from django.db import migrations

COMPOSITE_FKS = """
ALTER TABLE entities_entity
    ADD CONSTRAINT entities_entity_app_same_tenant
    FOREIGN KEY (organization_id, application_id)
    REFERENCES applications_application (organization_id, id);

ALTER TABLE entities_entityversion
    ADD CONSTRAINT entities_version_entity_same_tenant
    FOREIGN KEY (organization_id, entity_id)
    REFERENCES entities_entity (organization_id, id);

ALTER TABLE entities_entityfield
    ADD CONSTRAINT entities_field_entity_same_tenant
    FOREIGN KEY (organization_id, entity_id)
    REFERENCES entities_entity (organization_id, id);

ALTER TABLE entities_entity
    ADD CONSTRAINT entities_entity_active_version_same_entity
    FOREIGN KEY (organization_id, id, active_version_id)
    REFERENCES entities_entityversion (organization_id, entity_id, id);
"""

DROP_COMPOSITE_FKS = """
ALTER TABLE entities_entity
    DROP CONSTRAINT IF EXISTS entities_entity_active_version_same_entity;
ALTER TABLE entities_entityfield
    DROP CONSTRAINT IF EXISTS entities_field_entity_same_tenant;
ALTER TABLE entities_entityversion
    DROP CONSTRAINT IF EXISTS entities_version_entity_same_tenant;
ALTER TABLE entities_entity
    DROP CONSTRAINT IF EXISTS entities_entity_app_same_tenant;
"""

FORWARD = """
ALTER TABLE entities_entity ENABLE ROW LEVEL SECURITY;
ALTER TABLE entities_entity FORCE ROW LEVEL SECURITY;
ALTER TABLE entities_entityversion ENABLE ROW LEVEL SECURITY;
ALTER TABLE entities_entityversion FORCE ROW LEVEL SECURITY;
ALTER TABLE entities_entityfield ENABLE ROW LEVEL SECURITY;
ALTER TABLE entities_entityfield FORCE ROW LEVEL SECURITY;

CREATE POLICY entities_entity_tenant ON entities_entity
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

CREATE POLICY entities_entityversion_tenant ON entities_entityversion
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

CREATE POLICY entities_entityfield_tenant ON entities_entityfield
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS entities_entityfield_tenant ON entities_entityfield;
DROP POLICY IF EXISTS entities_entityversion_tenant ON entities_entityversion;
DROP POLICY IF EXISTS entities_entity_tenant ON entities_entity;
ALTER TABLE entities_entityfield NO FORCE ROW LEVEL SECURITY;
ALTER TABLE entities_entityfield DISABLE ROW LEVEL SECURITY;
ALTER TABLE entities_entityversion NO FORCE ROW LEVEL SECURITY;
ALTER TABLE entities_entityversion DISABLE ROW LEVEL SECURITY;
ALTER TABLE entities_entity NO FORCE ROW LEVEL SECURITY;
ALTER TABLE entities_entity DISABLE ROW LEVEL SECURITY;
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("entities", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(COMPOSITE_FKS, DROP_COMPOSITE_FKS),
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

from django.db import migrations

COMPOSITE_FKS = """
ALTER TABLE records_savedfilter
    ADD CONSTRAINT records_savedfilter_entity_same_tenant
    FOREIGN KEY (organization_id, entity_id)
    REFERENCES entities_entity (organization_id, id);

ALTER TABLE records_savedfilter
    ADD CONSTRAINT records_savedfilter_schema_same_entity
    FOREIGN KEY (organization_id, entity_id, schema_version_id)
    REFERENCES entities_entityversion (organization_id, entity_id, id);
"""

DROP_COMPOSITE_FKS = """
ALTER TABLE records_savedfilter
    DROP CONSTRAINT IF EXISTS records_savedfilter_schema_same_entity;
ALTER TABLE records_savedfilter
    DROP CONSTRAINT IF EXISTS records_savedfilter_entity_same_tenant;
"""

FORWARD = """
ALTER TABLE records_savedfilter ENABLE ROW LEVEL SECURITY;
ALTER TABLE records_savedfilter FORCE ROW LEVEL SECURITY;

CREATE POLICY records_savedfilter_tenant ON records_savedfilter
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS records_savedfilter_tenant ON records_savedfilter;
ALTER TABLE records_savedfilter NO FORCE ROW LEVEL SECURITY;
ALTER TABLE records_savedfilter DISABLE ROW LEVEL SECURITY;
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("records", "0013_saved_filters"),
    ]

    operations = [
        migrations.RunSQL(COMPOSITE_FKS, DROP_COMPOSITE_FKS),
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

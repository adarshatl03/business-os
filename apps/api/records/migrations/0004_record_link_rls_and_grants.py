from django.db import migrations

COMPOSITE_FKS = """
ALTER TABLE records_recordlink
    ADD CONSTRAINT records_link_source_same_entity
    FOREIGN KEY (organization_id, source_entity_id, source_record_id)
    REFERENCES records_entityrecord (organization_id, entity_id, id);

ALTER TABLE records_recordlink
    ADD CONSTRAINT records_link_target_same_entity
    FOREIGN KEY (organization_id, target_entity_id, target_record_id)
    REFERENCES records_entityrecord (organization_id, entity_id, id);

ALTER TABLE records_recordlink
    ADD CONSTRAINT records_link_source_field_same_tenant
    FOREIGN KEY (organization_id, source_field_id)
    REFERENCES entities_entityfield (organization_id, id);

ALTER TABLE records_recordlink
    ADD CONSTRAINT records_link_source_entity_same_tenant
    FOREIGN KEY (organization_id, source_entity_id)
    REFERENCES entities_entity (organization_id, id);

ALTER TABLE records_recordlink
    ADD CONSTRAINT records_link_target_entity_same_tenant
    FOREIGN KEY (organization_id, target_entity_id)
    REFERENCES entities_entity (organization_id, id);
"""

DROP_COMPOSITE_FKS = """
ALTER TABLE records_recordlink
    DROP CONSTRAINT IF EXISTS records_link_target_entity_same_tenant;
ALTER TABLE records_recordlink
    DROP CONSTRAINT IF EXISTS records_link_source_entity_same_tenant;
ALTER TABLE records_recordlink
    DROP CONSTRAINT IF EXISTS records_link_source_field_same_tenant;
ALTER TABLE records_recordlink
    DROP CONSTRAINT IF EXISTS records_link_target_same_entity;
ALTER TABLE records_recordlink
    DROP CONSTRAINT IF EXISTS records_link_source_same_entity;
"""

FORWARD = """
ALTER TABLE records_recordlink ENABLE ROW LEVEL SECURITY;
ALTER TABLE records_recordlink FORCE ROW LEVEL SECURITY;

CREATE POLICY records_recordlink_tenant ON records_recordlink
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS records_recordlink_tenant ON records_recordlink;
ALTER TABLE records_recordlink NO FORCE ROW LEVEL SECURITY;
ALTER TABLE records_recordlink DISABLE ROW LEVEL SECURITY;
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("records", "0003_record_links"),
    ]

    operations = [
        migrations.RunSQL(COMPOSITE_FKS, DROP_COMPOSITE_FKS),
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

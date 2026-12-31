from django.db import migrations

COMPOSITE_FKS = """
ALTER TABLE records_recordsequence
    ADD CONSTRAINT records_sequence_entity_same_tenant
    FOREIGN KEY (organization_id, entity_id)
    REFERENCES entities_entity (organization_id, id);

ALTER TABLE records_recordsequence
    ADD CONSTRAINT records_sequence_field_same_tenant
    FOREIGN KEY (organization_id, field_id)
    REFERENCES entities_entityfield (organization_id, id);
"""

DROP_COMPOSITE_FKS = """
ALTER TABLE records_recordsequence
    DROP CONSTRAINT IF EXISTS records_sequence_field_same_tenant;
ALTER TABLE records_recordsequence
    DROP CONSTRAINT IF EXISTS records_sequence_entity_same_tenant;
"""

FORWARD = """
ALTER TABLE records_recordsequence ENABLE ROW LEVEL SECURITY;
ALTER TABLE records_recordsequence FORCE ROW LEVEL SECURITY;

CREATE POLICY records_recordsequence_tenant ON records_recordsequence
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS records_recordsequence_tenant ON records_recordsequence;
ALTER TABLE records_recordsequence NO FORCE ROW LEVEL SECURITY;
ALTER TABLE records_recordsequence DISABLE ROW LEVEL SECURITY;
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("records", "0007_record_sequences"),
    ]

    operations = [
        migrations.RunSQL(COMPOSITE_FKS, DROP_COMPOSITE_FKS),
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

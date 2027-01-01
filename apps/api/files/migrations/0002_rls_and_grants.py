from django.db import migrations

COMPOSITE_FKS = """
ALTER TABLE files_recordattachment
    ADD CONSTRAINT files_attachment_record_same_tenant
    FOREIGN KEY (organization_id, record_id)
    REFERENCES records_entityrecord (organization_id, id);

ALTER TABLE files_recordattachment
    ADD CONSTRAINT files_attachment_field_same_tenant
    FOREIGN KEY (organization_id, field_id)
    REFERENCES entities_entityfield (organization_id, id);

ALTER TABLE files_recordattachment
    ADD CONSTRAINT files_attachment_file_same_tenant
    FOREIGN KEY (organization_id, file_id)
    REFERENCES files_storedfile (organization_id, id);
"""

DROP_COMPOSITE_FKS = """
ALTER TABLE files_recordattachment
    DROP CONSTRAINT IF EXISTS files_attachment_file_same_tenant;
ALTER TABLE files_recordattachment
    DROP CONSTRAINT IF EXISTS files_attachment_field_same_tenant;
ALTER TABLE files_recordattachment
    DROP CONSTRAINT IF EXISTS files_attachment_record_same_tenant;
"""

FORWARD = """
ALTER TABLE files_storedfile ENABLE ROW LEVEL SECURITY;
ALTER TABLE files_storedfile FORCE ROW LEVEL SECURITY;
ALTER TABLE files_recordattachment ENABLE ROW LEVEL SECURITY;
ALTER TABLE files_recordattachment FORCE ROW LEVEL SECURITY;

CREATE POLICY files_storedfile_tenant ON files_storedfile
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

CREATE POLICY files_recordattachment_tenant ON files_recordattachment
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS files_recordattachment_tenant ON files_recordattachment;
DROP POLICY IF EXISTS files_storedfile_tenant ON files_storedfile;
ALTER TABLE files_recordattachment NO FORCE ROW LEVEL SECURITY;
ALTER TABLE files_recordattachment DISABLE ROW LEVEL SECURITY;
ALTER TABLE files_storedfile NO FORCE ROW LEVEL SECURITY;
ALTER TABLE files_storedfile DISABLE ROW LEVEL SECURITY;
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("files", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(COMPOSITE_FKS, DROP_COMPOSITE_FKS),
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

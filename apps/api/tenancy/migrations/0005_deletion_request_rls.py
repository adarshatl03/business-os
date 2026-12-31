from django.db import migrations

FORWARD = """
ALTER TABLE tenancy_organizationdeletionrequest ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenancy_organizationdeletionrequest FORCE ROW LEVEL SECURITY;

CREATE POLICY tenancy_deletion_request_tenant ON tenancy_organizationdeletionrequest
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS tenancy_deletion_request_tenant ON tenancy_organizationdeletionrequest;
ALTER TABLE tenancy_organizationdeletionrequest NO FORCE ROW LEVEL SECURITY;
ALTER TABLE tenancy_organizationdeletionrequest DISABLE ROW LEVEL SECURITY;
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("tenancy", "0004_deletion_request"),
    ]

    operations = [
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

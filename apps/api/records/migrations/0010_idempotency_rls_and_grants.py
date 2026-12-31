from django.db import migrations

FORWARD = """
ALTER TABLE records_idempotencyreceipt ENABLE ROW LEVEL SECURITY;
ALTER TABLE records_idempotencyreceipt FORCE ROW LEVEL SECURITY;

CREATE POLICY records_idempotencyreceipt_tenant ON records_idempotencyreceipt
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS records_idempotencyreceipt_tenant ON records_idempotencyreceipt;
ALTER TABLE records_idempotencyreceipt NO FORCE ROW LEVEL SECURITY;
ALTER TABLE records_idempotencyreceipt DISABLE ROW LEVEL SECURITY;
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("records", "0009_idempotency_receipts"),
    ]

    operations = [
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

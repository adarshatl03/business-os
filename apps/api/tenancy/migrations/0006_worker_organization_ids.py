from django.db import migrations

FORWARD = """
CREATE OR REPLACE FUNCTION tenancy_worker_organization_ids()
RETURNS TABLE (organization_id uuid)
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT organization.id
    FROM tenancy_organization organization
    ORDER BY organization.id;
$$;

REVOKE ALL ON FUNCTION tenancy_worker_organization_ids() FROM PUBLIC;
"""

REVERSE = """
DROP FUNCTION IF EXISTS tenancy_worker_organization_ids();
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            "GRANT EXECUTE ON FUNCTION tenancy_worker_organization_ids() TO businessos_app"
        )


def ungrant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            "REVOKE EXECUTE ON FUNCTION tenancy_worker_organization_ids() FROM businessos_app"
        )


class Migration(migrations.Migration):
    dependencies = [
        ("tenancy", "0005_deletion_request_rls"),
    ]

    operations = [
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, ungrant_runtime),
    ]

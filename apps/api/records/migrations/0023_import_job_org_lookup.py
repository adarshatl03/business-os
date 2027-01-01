from django.db import migrations

FORWARD = """
CREATE OR REPLACE FUNCTION records_queued_import_job_organizations()
RETURNS TABLE (organization_id uuid)
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT DISTINCT job.organization_id
    FROM records_importjob job
    WHERE job.status IN ('queued', 'running', 'cancel_requested')
      AND job.expires_at > NOW();
$$;

REVOKE ALL ON FUNCTION records_queued_import_job_organizations() FROM PUBLIC;
"""

REVERSE = """
DROP FUNCTION IF EXISTS records_queued_import_job_organizations();
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            "GRANT EXECUTE ON FUNCTION records_queued_import_job_organizations() TO businessos_app"
        )


def ungrant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            "REVOKE EXECUTE ON FUNCTION records_queued_import_job_organizations() "
            "FROM businessos_app"
        )


class Migration(migrations.Migration):
    dependencies = [
        ("records", "0022_export_artifact_rls_and_grants"),
    ]

    operations = [
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, ungrant_runtime),
    ]

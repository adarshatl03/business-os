from django.db import migrations

FORWARD = """
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX IF NOT EXISTS records_own_active_idx
    ON records_entityrecord (organization_id, entity_id, created_by_id, id)
    WHERE deleted_at IS NULL;

CREATE OR REPLACE FUNCTION records_sync_field_query_indexes(p_field_id uuid)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public
AS $$
DECLARE
    field_row entities_entityfield%ROWTYPE;
    field_uuid text;
    hex text;
    eq_name text;
    text_name text;
    integer_name text;
    numeric_name text;
    trgm_name text;
    tenant uuid;
BEGIN
    SELECT * INTO field_row
    FROM entities_entityfield
    WHERE id = p_field_id;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'field not found';
    END IF;
    IF session_user = 'businessos_app' THEN
        tenant := NULLIF(current_setting('app.tenant_id', true), '')::uuid;
        IF tenant IS NULL OR field_row.organization_id <> tenant THEN
            RAISE EXCEPTION 'field not found';
        END IF;
    END IF;

    field_uuid := field_row.id::text;
    hex := replace(field_uuid, '-', '');
    eq_name := 'r_qe_' || hex;
    text_name := 'r_qt_' || hex;
    integer_name := 'r_qi_' || hex;
    numeric_name := 'r_qn_' || hex;
    trgm_name := 'r_qg_' || hex;

    EXECUTE format('DROP INDEX IF EXISTS %I', eq_name);
    EXECUTE format('DROP INDEX IF EXISTS %I', text_name);
    EXECUTE format('DROP INDEX IF EXISTS %I', integer_name);
    EXECUTE format('DROP INDEX IF EXISTS %I', numeric_name);
    EXECUTE format('DROP INDEX IF EXISTS %I', trgm_name);

    IF field_row.indexed IS NOT TRUE OR field_row.status = 'archived' THEN
        RETURN;
    END IF;
    IF field_row.field_type IN (
        'checkbox_group', 'multi_select', 'attachment'
    ) THEN
        RETURN;
    END IF;

    EXECUTE format(
        'CREATE INDEX IF NOT EXISTS %I ON records_entityrecord '
        '(organization_id, entity_id, ((data -> %L))) WHERE deleted_at IS NULL',
        eq_name,
        field_uuid
    );

    IF field_row.field_type IN (
        'text', 'multiline', 'email', 'url', 'phone',
        'auto_number', 'workflow_status',
        'date', 'time', 'datetime', 'created_at', 'updated_at'
    ) THEN
        EXECUTE format(
            'CREATE INDEX IF NOT EXISTS %I ON records_entityrecord '
            '(organization_id, entity_id, ((data ->> %L))) WHERE deleted_at IS NULL',
            text_name,
            field_uuid
        );
    END IF;

    IF field_row.field_type IN (
        'text', 'multiline', 'email', 'url', 'phone',
        'auto_number', 'workflow_status'
    ) THEN
        EXECUTE format(
            'CREATE INDEX IF NOT EXISTS %I ON records_entityrecord '
            'USING gin ((data ->> %L) gin_trgm_ops) WHERE deleted_at IS NULL',
            trgm_name,
            field_uuid
        );
    END IF;

    IF field_row.field_type = 'integer' THEN
        EXECUTE format(
            'CREATE INDEX IF NOT EXISTS %I ON records_entityrecord '
            '(organization_id, entity_id, (((data ->> %L))::integer)) '
            'WHERE deleted_at IS NULL',
            integer_name,
            field_uuid
        );
    END IF;

    IF field_row.field_type IN ('decimal', 'currency', 'percentage') THEN
        EXECUTE format(
            'CREATE INDEX IF NOT EXISTS %I ON records_entityrecord '
            '(organization_id, entity_id, (((data ->> %L))::numeric(38, 10))) '
            'WHERE deleted_at IS NULL',
            numeric_name,
            field_uuid
        );
    END IF;
END;
$$;

REVOKE ALL ON FUNCTION records_sync_field_query_indexes(uuid) FROM PUBLIC;
"""

REVERSE = """
DROP FUNCTION IF EXISTS records_sync_field_query_indexes(uuid);
DROP INDEX IF EXISTS records_own_active_idx;
"""


def backfill_indexed_fields(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    EntityField = apps.get_model("entities", "EntityField")
    with schema_editor.connection.cursor() as cursor:
        indexed_ids = (
            EntityField.objects.filter(indexed=True)
            .exclude(status="archived")
            .values_list("id", flat=True)
        )
        for field_id in indexed_ids:
            cursor.execute("SELECT records_sync_field_query_indexes(%s)", [str(field_id)])


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            "GRANT EXECUTE ON FUNCTION records_sync_field_query_indexes(uuid) TO businessos_app"
        )


class Migration(migrations.Migration):
    dependencies = [
        ("records", "0014_saved_filter_rls_and_grants"),
        ("entities", "0007_field_sort_order"),
    ]

    operations = [
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(backfill_indexed_fields, migrations.RunPython.noop),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

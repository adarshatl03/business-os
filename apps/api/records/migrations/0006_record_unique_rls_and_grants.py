from django.db import migrations

TEXT_FAMILY = {"text", "multiline", "email", "url", "phone"}

COMPOSITE_FKS = """
ALTER TABLE records_recorduniquevalue
    ADD CONSTRAINT records_unique_record_same_entity
    FOREIGN KEY (organization_id, entity_id, record_id)
    REFERENCES records_entityrecord (organization_id, entity_id, id);

ALTER TABLE records_recorduniquevalue
    ADD CONSTRAINT records_unique_entity_same_tenant
    FOREIGN KEY (organization_id, entity_id)
    REFERENCES entities_entity (organization_id, id);

ALTER TABLE records_recorduniquevalue
    ADD CONSTRAINT records_unique_field_same_tenant
    FOREIGN KEY (organization_id, field_id)
    REFERENCES entities_entityfield (organization_id, id);
"""

DROP_COMPOSITE_FKS = """
ALTER TABLE records_recorduniquevalue
    DROP CONSTRAINT IF EXISTS records_unique_field_same_tenant;
ALTER TABLE records_recorduniquevalue
    DROP CONSTRAINT IF EXISTS records_unique_entity_same_tenant;
ALTER TABLE records_recorduniquevalue
    DROP CONSTRAINT IF EXISTS records_unique_record_same_entity;
"""

FORWARD = """
ALTER TABLE records_recorduniquevalue ENABLE ROW LEVEL SECURITY;
ALTER TABLE records_recorduniquevalue FORCE ROW LEVEL SECURITY;

CREATE POLICY records_recorduniquevalue_tenant ON records_recorduniquevalue
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS records_recorduniquevalue_tenant ON records_recorduniquevalue;
ALTER TABLE records_recorduniquevalue NO FORCE ROW LEVEL SECURITY;
ALTER TABLE records_recorduniquevalue DISABLE ROW LEVEL SECURITY;
"""


def _canonical_unique_reservation(field_type: str, value):  # type: ignore[no-untyped-def]
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        if value == "" and field_type in TEXT_FAMILY:
            return None
        return value
    return None


def backfill_unique_values(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    EntityRecord = apps.get_model("records", "EntityRecord")
    EntityField = apps.get_model("entities", "EntityField")
    RecordUniqueValue = apps.get_model("records", "RecordUniqueValue")
    unique_fields = {
        field.id: field for field in EntityField.objects.filter(unique=True).iterator()
    }
    for record in EntityRecord.objects.filter(deleted_at__isnull=True).iterator():
        if not isinstance(record.data, dict):
            continue
        for field_id, field in unique_fields.items():
            if field.entity_id != record.entity_id:
                continue
            key = str(field_id)
            if key not in record.data:
                continue
            canonical = _canonical_unique_reservation(field.field_type, record.data[key])
            if canonical is None:
                continue
            RecordUniqueValue.objects.create(
                organization_id=record.organization_id,
                entity_id=record.entity_id,
                field_id=field.id,
                record_id=record.id,
                canonical_value=canonical,
            )


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("records", "0005_record_unique_values"),
    ]

    operations = [
        migrations.RunSQL(COMPOSITE_FKS, DROP_COMPOSITE_FKS),
        migrations.RunPython(backfill_unique_values, migrations.RunPython.noop),
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

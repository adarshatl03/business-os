from django.db import migrations

COMPOSITE_FKS = """
ALTER TABLE records_recordrevision
    ADD CONSTRAINT records_revision_record_same_entity
    FOREIGN KEY (organization_id, entity_id, record_id)
    REFERENCES records_entityrecord (organization_id, entity_id, id);

ALTER TABLE records_recordrevision
    ADD CONSTRAINT records_revision_entity_same_tenant
    FOREIGN KEY (organization_id, entity_id)
    REFERENCES entities_entity (organization_id, id);

ALTER TABLE records_recordrevision
    ADD CONSTRAINT records_revision_schema_same_entity
    FOREIGN KEY (organization_id, entity_id, schema_version_id)
    REFERENCES entities_entityversion (organization_id, entity_id, id);

ALTER TABLE records_recordrevision
    ADD CONSTRAINT records_revision_audit_same_tenant
    FOREIGN KEY (organization_id, audit_event_id)
    REFERENCES audit_auditevent (organization_id, id);
"""

DROP_COMPOSITE_FKS = """
ALTER TABLE records_recordrevision
    DROP CONSTRAINT IF EXISTS records_revision_audit_same_tenant;
ALTER TABLE records_recordrevision
    DROP CONSTRAINT IF EXISTS records_revision_schema_same_entity;
ALTER TABLE records_recordrevision
    DROP CONSTRAINT IF EXISTS records_revision_entity_same_tenant;
ALTER TABLE records_recordrevision
    DROP CONSTRAINT IF EXISTS records_revision_record_same_entity;
"""

FORWARD = """
ALTER TABLE records_recordrevision ENABLE ROW LEVEL SECURITY;
ALTER TABLE records_recordrevision FORCE ROW LEVEL SECURITY;

CREATE POLICY records_recordrevision_tenant ON records_recordrevision
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS records_recordrevision_tenant ON records_recordrevision;
ALTER TABLE records_recordrevision NO FORCE ROW LEVEL SECURITY;
ALTER TABLE records_recordrevision DISABLE ROW LEVEL SECURITY;
"""


def backfill_revisions(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    EntityRecord = apps.get_model("records", "EntityRecord")
    RecordRevision = apps.get_model("records", "RecordRevision")
    for record in EntityRecord.objects.all().iterator():
        snapshot = record.data if isinstance(record.data, dict) else {}
        if record.deleted_at:
            event = "delete"
        elif record.record_version > 1:
            event = "update"
        else:
            event = "create"
        RecordRevision.objects.create(
            organization_id=record.organization_id,
            record_id=record.id,
            entity_id=record.entity_id,
            schema_version_id=record.schema_version_id,
            record_version=record.record_version,
            event=event,
            snapshot=snapshot,
            diff={},
            actor_id=record.updated_by_id,
        )


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("records", "0011_record_revisions"),
    ]

    operations = [
        migrations.RunSQL(COMPOSITE_FKS, DROP_COMPOSITE_FKS),
        migrations.RunPython(backfill_revisions, migrations.RunPython.noop),
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

from django.db import migrations

COMPOSITE_FKS = """
ALTER TABLE forms_form
    ADD CONSTRAINT forms_form_app_same_tenant
    FOREIGN KEY (organization_id, application_id)
    REFERENCES applications_application (organization_id, id);

ALTER TABLE forms_form
    ADD CONSTRAINT forms_form_entity_same_tenant
    FOREIGN KEY (organization_id, application_id, entity_id)
    REFERENCES entities_entity (organization_id, application_id, id);

ALTER TABLE forms_formversion
    ADD CONSTRAINT forms_version_form_same_tenant
    FOREIGN KEY (organization_id, form_id)
    REFERENCES forms_form (organization_id, id);

ALTER TABLE forms_form
    ADD CONSTRAINT forms_form_active_version_same_form
    FOREIGN KEY (organization_id, id, active_version_id)
    REFERENCES forms_formversion (organization_id, form_id, id);
"""

DROP_COMPOSITE_FKS = """
ALTER TABLE forms_form
    DROP CONSTRAINT IF EXISTS forms_form_active_version_same_form;
ALTER TABLE forms_formversion
    DROP CONSTRAINT IF EXISTS forms_version_form_same_tenant;
ALTER TABLE forms_form
    DROP CONSTRAINT IF EXISTS forms_form_entity_same_tenant;
ALTER TABLE forms_form
    DROP CONSTRAINT IF EXISTS forms_form_app_same_tenant;
"""

FORWARD = """
ALTER TABLE forms_form ENABLE ROW LEVEL SECURITY;
ALTER TABLE forms_form FORCE ROW LEVEL SECURITY;
ALTER TABLE forms_formversion ENABLE ROW LEVEL SECURITY;
ALTER TABLE forms_formversion FORCE ROW LEVEL SECURITY;

CREATE POLICY forms_form_tenant ON forms_form
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);

CREATE POLICY forms_formversion_tenant ON forms_formversion
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS forms_formversion_tenant ON forms_formversion;
DROP POLICY IF EXISTS forms_form_tenant ON forms_form;
ALTER TABLE forms_formversion NO FORCE ROW LEVEL SECURITY;
ALTER TABLE forms_formversion DISABLE ROW LEVEL SECURITY;
ALTER TABLE forms_form NO FORCE ROW LEVEL SECURITY;
ALTER TABLE forms_form DISABLE ROW LEVEL SECURITY;
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("forms", "0001_initial"),
    ]

    operations = [
        migrations.RunSQL(COMPOSITE_FKS, DROP_COMPOSITE_FKS),
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

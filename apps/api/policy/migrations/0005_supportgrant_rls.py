from django.db import migrations

FORWARD = """
ALTER TABLE policy_supportgrant ENABLE ROW LEVEL SECURITY;
ALTER TABLE policy_supportgrant FORCE ROW LEVEL SECURITY;

CREATE POLICY policy_supportgrant_tenant ON policy_supportgrant
    USING (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid)
    WITH CHECK (organization_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid);
"""

REVERSE = """
DROP POLICY IF EXISTS policy_supportgrant_tenant ON policy_supportgrant;
ALTER TABLE policy_supportgrant NO FORCE ROW LEVEL SECURITY;
ALTER TABLE policy_supportgrant DISABLE ROW LEVEL SECURITY;
"""


def seed_support_approve(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    Organization = apps.get_model("tenancy", "Organization")
    Role = apps.get_model("policy", "Role")
    PermissionPolicy = apps.get_model("policy", "PermissionPolicy")
    for organization in Organization.objects.all():
        role = Role.objects.filter(organization=organization, key="owner").first()
        if role is None:
            continue
        PermissionPolicy.objects.get_or_create(
            organization=organization,
            role=role,
            scope_type="organization",
            scope_id=None,
            action="support.grant.approve",
            effect="allow",
            defaults={"predicate": {}},
        )


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("policy", "0004_supportgrant"),
    ]

    operations = [
        migrations.RunPython(seed_support_approve, migrations.RunPython.noop),
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

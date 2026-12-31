from django.db import migrations

FORWARD = """
CREATE OR REPLACE FUNCTION tenancy_lookup_invitation_for_accept(p_id uuid, p_digest text)
RETURNS TABLE (
    id uuid,
    organization_id uuid,
    email text,
    role text,
    status text,
    expires_at timestamptz,
    organization_status text
)
LANGUAGE sql
SECURITY DEFINER
SET search_path = public
AS $$
    SELECT
        invitation.id,
        invitation.organization_id,
        invitation.email::text,
        invitation.role::text,
        invitation.status::text,
        invitation.expires_at,
        organization.status::text
    FROM tenancy_invitation invitation
    JOIN tenancy_organization organization
      ON organization.id = invitation.organization_id
    WHERE invitation.id = p_id
      AND invitation.token_digest = p_digest;
$$;

REVOKE ALL ON FUNCTION tenancy_lookup_invitation_for_accept(uuid, text) FROM PUBLIC;
"""

REVERSE = """
DROP FUNCTION IF EXISTS tenancy_lookup_invitation_for_accept(uuid, text);
"""


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()
    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            "GRANT EXECUTE ON FUNCTION tenancy_lookup_invitation_for_accept(uuid, text) "
            "TO businessos_app"
        )


class Migration(migrations.Migration):
    dependencies = [
        ("tenancy", "0002_tenant_rls"),
    ]

    operations = [
        migrations.RunSQL(FORWARD, REVERSE),
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

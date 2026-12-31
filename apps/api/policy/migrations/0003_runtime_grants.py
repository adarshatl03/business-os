from django.db import migrations


def grant_runtime(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    if schema_editor.connection.vendor != "postgresql":
        return
    from tenancy.db_roles import grant_runtime_on_current_database

    grant_runtime_on_current_database()


class Migration(migrations.Migration):
    dependencies = [
        ("policy", "0002_rls_and_seed"),
        ("sessions", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(grant_runtime, migrations.RunPython.noop),
    ]

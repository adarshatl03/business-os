from django.db import migrations

FORWARD = """
ALTER INDEX IF EXISTS records_importpreview_actor_idx RENAME TO records_imprev_actor_idx;
"""

REVERSE = """
ALTER INDEX IF EXISTS records_imprev_actor_idx RENAME TO records_importpreview_actor_idx;
"""


class Migration(migrations.Migration):
    dependencies = [
        ("records", "0017_import_preview_rls_and_grants"),
    ]

    operations = [
        migrations.RunSQL(FORWARD, REVERSE),
    ]

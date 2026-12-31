from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("applications", "0002_rls_and_grants"),
    ]

    operations = [
        migrations.AddField(
            model_name="applicationversion",
            name="source_draft_revision",
            field=models.PositiveIntegerField(default=1),
        ),
        migrations.AddConstraint(
            model_name="applicationversion",
            constraint=models.CheckConstraint(
                condition=models.Q(source_draft_revision__gte=1),
                name="applications_version_source_draft_positive",
            ),
        ),
    ]

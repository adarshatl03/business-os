# Generated manually for E11-06 dry-run previews.

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("applications", "0003_version_source_draft_revision"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SchemaMigrationPreview",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("draft_revision", models.PositiveIntegerField()),
                ("report", models.JSONField(blank=True, default=dict)),
                ("checksum", models.CharField(max_length=128)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "application",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="schema_migration_previews",
                        to="applications.application",
                    ),
                ),
                (
                    "approved_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="approved_schema_migration_previews",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "created_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="created_schema_migration_previews",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "organization",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="schema_migration_previews",
                        to="tenancy.organization",
                    ),
                ),
            ],
        ),
        migrations.AddConstraint(
            model_name="schemamigrationpreview",
            constraint=models.UniqueConstraint(
                fields=("organization", "id"),
                name="applications_migpreview_org_id_uniq",
            ),
        ),
        migrations.AddConstraint(
            model_name="schemamigrationpreview",
            constraint=models.CheckConstraint(
                condition=models.Q(("draft_revision__gte", 1)),
                name="applications_migpreview_draft_revision_positive",
            ),
        ),
        migrations.AddConstraint(
            model_name="schemamigrationpreview",
            constraint=models.CheckConstraint(
                condition=models.Q(("checksum", ""), _negated=True),
                name="applications_migpreview_checksum_present",
            ),
        ),
    ]

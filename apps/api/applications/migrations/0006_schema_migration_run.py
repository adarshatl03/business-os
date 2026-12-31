# Generated manually for E11-11 migration history.

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("applications", "0005_schema_migration_preview_rls"),
        ("tenancy", "0005_deletion_request_rls"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SchemaMigrationRun",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("draft_revision", models.PositiveIntegerField()),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("running", "Running"),
                            ("succeeded", "Succeeded"),
                            ("failed", "Failed"),
                        ],
                        default="running",
                        max_length=16,
                    ),
                ),
                ("progress", models.PositiveIntegerField(default=0)),
                ("source_version_id", models.UUIDField(blank=True, null=True)),
                ("published_version_id", models.UUIDField(blank=True, null=True)),
                ("impacted_record_count", models.PositiveIntegerField(default=0)),
                ("invalid_row_count", models.PositiveIntegerField(default=0)),
                ("scanned_record_count", models.PositiveIntegerField(default=0)),
                ("failure_code", models.CharField(blank=True, default="", max_length=64)),
                ("failure_message", models.CharField(blank=True, default="", max_length=240)),
                ("reconciliation", models.JSONField(blank=True, default=dict)),
                ("started_at", models.DateTimeField()),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "application",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="schema_migration_runs",
                        to="applications.application",
                    ),
                ),
                (
                    "approved_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="approved_schema_migration_runs",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "executed_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="executed_schema_migration_runs",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "organization",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="schema_migration_runs",
                        to="tenancy.organization",
                    ),
                ),
                (
                    "preview",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="runs",
                        to="applications.schemamigrationpreview",
                    ),
                ),
                (
                    "previewed_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="previewed_schema_migration_runs",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
        ),
        migrations.AddConstraint(
            model_name="schemamigrationrun",
            constraint=models.UniqueConstraint(
                fields=("organization", "id"),
                name="applications_migrun_org_id_uniq",
            ),
        ),
        migrations.AddConstraint(
            model_name="schemamigrationrun",
            constraint=models.CheckConstraint(
                condition=models.Q(("draft_revision__gte", 1)),
                name="applications_migrun_draft_revision_positive",
            ),
        ),
        migrations.AddConstraint(
            model_name="schemamigrationrun",
            constraint=models.CheckConstraint(
                condition=models.Q(("status__in", ["running", "succeeded", "failed"])),
                name="applications_migrun_status_valid",
            ),
        ),
        migrations.AddConstraint(
            model_name="schemamigrationrun",
            constraint=models.CheckConstraint(
                condition=models.Q(("progress__gte", 0), ("progress__lte", 100)),
                name="applications_migrun_progress_range",
            ),
        ),
    ]

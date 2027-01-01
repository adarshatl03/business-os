# Generated for E18-09 export artifacts.

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("entities", "0008_entity_draft_form_selection"),
        ("records", "0020_import_job_rls_and_grants"),
        ("tenancy", "0005_deletion_request_rls"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ExportArtifact",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("request", models.JSONField(default=dict)),
                (
                    "status",
                    models.CharField(
                        choices=[("succeeded", "Succeeded"), ("expired", "Expired")],
                        default="succeeded",
                        max_length=16,
                    ),
                ),
                ("row_count", models.PositiveIntegerField(default=0)),
                ("expires_at", models.DateTimeField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "actor",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="export_artifacts",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "entity",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="export_artifacts",
                        to="entities.entity",
                    ),
                ),
                (
                    "organization",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="export_artifacts",
                        to="tenancy.organization",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("organization", "id"),
                        name="records_expart_org_id_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("status__in", ["succeeded", "expired"])),
                        name="records_expart_status_valid",
                    ),
                ],
                "indexes": [
                    models.Index(
                        fields=["organization", "expires_at"],
                        name="records_expart_expiry_idx",
                    ),
                ],
            },
        ),
    ]

# Generated for E18-02 import preview staging.

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("entities", "0007_field_sort_order"),
        ("records", "0015_query_indexes"),
        ("tenancy", "0005_deletion_request_rls"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ImportPreview",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("filename", models.CharField(max_length=255)),
                (
                    "source_format",
                    models.CharField(choices=[("csv", "CSV"), ("xlsx", "XLSX")], max_length=8),
                ),
                ("encoding", models.CharField(blank=True, default="", max_length=32)),
                ("headers", models.JSONField(default=list)),
                ("rows", models.JSONField(default=list)),
                ("mapping", models.JSONField(blank=True, null=True)),
                (
                    "status",
                    models.CharField(
                        choices=[("preview", "Preview")], default="preview", max_length=16
                    ),
                ),
                ("byte_size", models.PositiveIntegerField()),
                ("row_count", models.PositiveIntegerField()),
                ("expires_at", models.DateTimeField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "actor",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="import_previews",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "entity",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="import_previews",
                        to="entities.entity",
                    ),
                ),
                (
                    "organization",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="import_previews",
                        to="tenancy.organization",
                    ),
                ),
                (
                    "schema_version",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name="import_previews",
                        to="entities.entityversion",
                    ),
                ),
            ],
            options={
                "constraints": [
                    models.UniqueConstraint(
                        fields=("organization", "id"),
                        name="records_importpreview_org_id_uniq",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("status", "preview")),
                        name="records_importpreview_status_preview",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("source_format__in", ["csv", "xlsx"])),
                        name="records_importpreview_format_valid",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("filename", ""), _negated=True),
                        name="records_importpreview_filename_present",
                    ),
                    models.CheckConstraint(
                        condition=models.Q(("byte_size__gte", 1)),
                        name="records_importpreview_byte_size_positive",
                    ),
                ],
                "indexes": [
                    models.Index(
                        fields=["organization", "actor", "expires_at"],
                        name="records_imprev_actor_idx",
                    ),
                ],
            },
        ),
    ]

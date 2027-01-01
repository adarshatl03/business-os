# Generated manually from views.models to keep ruff line length.

import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("applications", "0007_schema_migration_run_rls"),
        ("entities", "0008_entity_draft_form_selection"),
        ("tenancy", "0006_worker_organization_ids"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="View",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("name", models.CharField(max_length=120)),
                ("alias", models.SlugField(max_length=63)),
                (
                    "status",
                    models.CharField(
                        choices=[("active", "Active"), ("archived", "Archived")],
                        default="active",
                        max_length=16,
                    ),
                ),
                ("draft_revision", models.PositiveIntegerField(default=1)),
                ("draft_definition", models.JSONField(blank=True, default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "application",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="views",
                        to="applications.application",
                    ),
                ),
                (
                    "entity",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="views",
                        to="entities.entity",
                    ),
                ),
                (
                    "organization",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="views",
                        to="tenancy.organization",
                    ),
                ),
            ],
        ),
        migrations.CreateModel(
            name="ViewVersion",
            fields=[
                (
                    "id",
                    models.UUIDField(
                        default=uuid.uuid4, editable=False, primary_key=True, serialize=False
                    ),
                ),
                ("sequence", models.PositiveIntegerField()),
                ("schema", models.JSONField(blank=True, default=dict)),
                ("checksum", models.CharField(max_length=128)),
                ("published_at", models.DateTimeField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "organization",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="view_versions",
                        to="tenancy.organization",
                    ),
                ),
                (
                    "published_by",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="published_view_versions",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "view",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="versions",
                        to="views.view",
                    ),
                ),
            ],
        ),
        migrations.AddField(
            model_name="view",
            name="active_version",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="active_for_views",
                to="views.viewversion",
            ),
        ),
        migrations.AddConstraint(
            model_name="viewversion",
            constraint=models.UniqueConstraint(
                fields=("organization", "id"), name="views_version_org_id_uniq"
            ),
        ),
        migrations.AddConstraint(
            model_name="viewversion",
            constraint=models.UniqueConstraint(
                fields=("organization", "view", "id"),
                name="views_version_org_view_id_uniq",
            ),
        ),
        migrations.AddConstraint(
            model_name="viewversion",
            constraint=models.UniqueConstraint(
                fields=("view", "sequence"), name="views_version_view_sequence_uniq"
            ),
        ),
        migrations.AddConstraint(
            model_name="viewversion",
            constraint=models.CheckConstraint(
                condition=models.Q(("sequence__gte", 1)),
                name="views_version_sequence_positive",
            ),
        ),
        migrations.AddConstraint(
            model_name="viewversion",
            constraint=models.CheckConstraint(
                condition=models.Q(("checksum", ""), _negated=True),
                name="views_version_checksum_present",
            ),
        ),
        migrations.AddConstraint(
            model_name="view",
            constraint=models.UniqueConstraint(
                fields=("organization", "id"), name="views_view_org_id_uniq"
            ),
        ),
        migrations.AddConstraint(
            model_name="view",
            constraint=models.UniqueConstraint(
                fields=("organization", "application", "id"),
                name="views_view_org_app_id_uniq",
            ),
        ),
        migrations.AddConstraint(
            model_name="view",
            constraint=models.UniqueConstraint(
                fields=("entity", "alias"), name="views_view_entity_alias_uniq"
            ),
        ),
        migrations.AddConstraint(
            model_name="view",
            constraint=models.CheckConstraint(
                condition=models.Q(("status__in", ["active", "archived"])),
                name="views_view_status_valid",
            ),
        ),
        migrations.AddConstraint(
            model_name="view",
            constraint=models.CheckConstraint(
                condition=models.Q(("draft_revision__gte", 1)),
                name="views_view_draft_revision_positive",
            ),
        ),
        migrations.AddConstraint(
            model_name="view",
            constraint=models.CheckConstraint(
                condition=models.Q(("name", ""), _negated=True),
                name="views_view_name_present",
            ),
        ),
        migrations.AddConstraint(
            model_name="view",
            constraint=models.CheckConstraint(
                condition=models.Q(("alias", ""), _negated=True),
                name="views_view_alias_present",
            ),
        ),
    ]

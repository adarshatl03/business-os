from django.db import migrations, models


def assign_field_sort_order(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    EntityField = apps.get_model("entities", "EntityField")
    entity_ids = EntityField.objects.values_list("entity_id", flat=True).distinct()
    for entity_id in entity_ids:
        fields = list(EntityField.objects.filter(entity_id=entity_id).order_by("created_at", "id"))
        for index, field in enumerate(fields):
            if field.sort_order != index:
                EntityField.objects.filter(pk=field.pk).update(sort_order=index)


class Migration(migrations.Migration):
    dependencies = [
        ("entities", "0006_system_field_types"),
    ]

    operations = [
        migrations.AddField(
            model_name="entityfield",
            name="sort_order",
            field=models.PositiveIntegerField(default=0),
        ),
        migrations.RunPython(assign_field_sort_order, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name="entityfield",
            constraint=models.UniqueConstraint(
                condition=models.Q(("status__in", ["active", "deprecated"])),
                fields=("entity", "sort_order"),
                name="entities_field_entity_order_uniq",
            ),
        ),
    ]

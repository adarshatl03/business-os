from django.db import migrations, models


def empty_form_selection() -> dict:
    return {
        "formatVersion": 1,
        "actions": {"create": None, "edit": None, "view": None},
        "views": [],
    }


class Migration(migrations.Migration):
    dependencies = [
        ("entities", "0007_field_sort_order"),
    ]

    operations = [
        migrations.AddField(
            model_name="entity",
            name="draft_form_selection",
            field=models.JSONField(blank=True, default=empty_form_selection),
        ),
    ]

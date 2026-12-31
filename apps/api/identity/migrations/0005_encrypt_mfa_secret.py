from django.db import migrations, models


def encrypt_existing_mfa_secrets(apps, schema_editor) -> None:  # type: ignore[no-untyped-def]
    from identity.mfa_crypto import decrypt_mfa_secret, encrypt_mfa_secret

    User = apps.get_model("identity", "User")
    for user in User.objects.exclude(mfa_secret="").iterator():
        stored = user.mfa_secret
        if decrypt_mfa_secret(stored):
            continue
        user.mfa_secret = encrypt_mfa_secret(stored)
        user.save(update_fields=["mfa_secret"])


class Migration(migrations.Migration):
    dependencies = [
        ("identity", "0004_mfa"),
    ]

    operations = [
        migrations.AlterField(
            model_name="user",
            name="mfa_secret",
            field=models.CharField(blank=True, default="", max_length=255),
        ),
        migrations.RunPython(encrypt_existing_mfa_secrets, migrations.RunPython.noop),
    ]

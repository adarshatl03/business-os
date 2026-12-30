from django.core.management.base import BaseCommand, CommandError
from django.db import connection

from bootstrap.models import EnvironmentSeed


class Command(BaseCommand):
    help = "Insert synthetic local seed markers. Does not load customer data."

    def handle(self, *args, **options):
        engine = connection.settings_dict["ENGINE"]
        if engine != "django.db.backends.postgresql":
            raise CommandError("seed_synthetic requires PostgreSQL via DATABASE_URL.")

        marker, created = EnvironmentSeed.objects.update_or_create(
            key="local-dev",
            defaults={
                "payload": {
                    "kind": "synthetic",
                    "note": "Local bootstrap only. No customer records.",
                }
            },
        )
        action = "created" if created else "updated"
        self.stdout.write(self.style.SUCCESS(f"Synthetic seed {action}: {marker.key}"))

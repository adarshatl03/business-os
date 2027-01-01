from django.core.management.base import BaseCommand

from files.object_storage import ensure_private_bucket


class Command(BaseCommand):
    help = "Create the environment bucket and verify anonymous object access is denied."

    def handle(self, *args, **options) -> None:  # type: ignore[no-untyped-def]
        bucket = ensure_private_bucket()
        self.stdout.write(f"Private object-storage bucket {bucket} is ready.")

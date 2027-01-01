from uuid import UUID

from django.core.management.base import BaseCommand, CommandError

from files.cleanup import cleanup_organization_files
from tenancy.models import Organization


class Command(BaseCommand):
    help = "Delete expired unattached files and orphan objects for one organization or all."

    def add_arguments(self, parser) -> None:  # type: ignore[no-untyped-def]
        parser.add_argument("--organization-id", dest="organization_id")

    def handle(self, *args, **options):  # type: ignore[no-untyped-def]
        raw_id = options.get("organization_id")
        if raw_id:
            try:
                organization_id = UUID(str(raw_id))
            except ValueError as exc:
                raise CommandError("organization-id must be a UUID.") from exc
            organizations = Organization.objects.filter(pk=organization_id)
            if not organizations.exists():
                raise CommandError("Organization not found.")
        else:
            organizations = Organization.objects.all()
        deleted_files = 0
        deleted_objects = 0
        for organization in organizations:
            result = cleanup_organization_files(organization=organization)
            deleted_files += result.deleted_files
            deleted_objects += result.deleted_objects
        self.stdout.write(
            self.style.SUCCESS(f"Deleted {deleted_files} files and {deleted_objects} objects.")
        )

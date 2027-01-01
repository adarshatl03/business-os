from uuid import UUID

from django.core.management.base import BaseCommand, CommandError

from records.export_records import cleanup_expired_export_artifacts
from tenancy.models import Organization


class Command(BaseCommand):
    help = "Delete expired export artifacts for one organization or all."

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
        deleted = 0
        for organization in organizations:
            deleted += cleanup_expired_export_artifacts(organization=organization)
        self.stdout.write(self.style.SUCCESS(f"Deleted {deleted} export artifacts."))

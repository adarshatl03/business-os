from uuid import UUID

from django.core.management.base import BaseCommand, CommandError

from records.import_jobs import process_queued_import_jobs
from tenancy.models import Organization


class Command(BaseCommand):
    help = "Process queued import jobs with tenant context on every batch."

    def add_arguments(self, parser) -> None:  # type: ignore[no-untyped-def]
        parser.add_argument("--organization-id", dest="organization_id")

    def handle(self, *args, **options):  # type: ignore[no-untyped-def]
        raw_id = options.get("organization_id")
        organization = None
        if raw_id:
            try:
                organization_id = UUID(str(raw_id))
            except ValueError as exc:
                raise CommandError("organization-id must be a UUID.") from exc
            organization = Organization.objects.filter(pk=organization_id).first()
            if organization is None:
                raise CommandError("Organization not found.")
        processed = process_queued_import_jobs(organization=organization)
        self.stdout.write(self.style.SUCCESS(f"Processed {processed} import jobs."))

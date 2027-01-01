from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from records.export_records import cleanup_expired_export_artifacts
from tenancy.worker import load_worker_organization, worker_organization_ids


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
            organization_ids = [organization_id]
        else:
            organization_ids = worker_organization_ids()
        deleted = 0
        for organization_id in organization_ids:
            organization = load_worker_organization(organization_id)
            if organization is None:
                if raw_id:
                    raise CommandError("Organization not found.")
                continue
            with transaction.atomic():
                deleted += cleanup_expired_export_artifacts(organization=organization)
        self.stdout.write(self.style.SUCCESS(f"Deleted {deleted} export artifacts."))

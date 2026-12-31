from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from identity.email import normalize_email
from identity.mfa import disable_mfa
from identity.models import User


class Command(BaseCommand):
    help = (
        "Disable MFA after out-of-band identity verification. "
        "Revokes sessions and requires re-enrollment. Does not print secrets."
    )

    def add_arguments(self, parser) -> None:  # type: ignore[no-untyped-def]
        parser.add_argument("--email", required=True)
        parser.add_argument("--confirm-email", required=True)

    def handle(self, *args, **options):  # type: ignore[no-untyped-def]
        try:
            email = normalize_email(options["email"])
            confirm_email = normalize_email(options["confirm_email"])
        except ValidationError as exc:
            raise CommandError("Enter a valid email address.") from exc
        if email != confirm_email:
            raise CommandError("Email confirmation does not match.")
        try:
            user = User.objects.get(email=email)
        except User.DoesNotExist as exc:
            raise CommandError("No account matches that email.") from exc
        revoked = disable_mfa(user)
        self.stdout.write(
            self.style.SUCCESS(
                f"Disabled MFA for {email} and revoked {revoked} session(s). "
                "The account must enroll again."
            )
        )

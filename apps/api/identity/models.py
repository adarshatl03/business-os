from __future__ import annotations

import uuid

from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.functions import Lower, Trim

from identity.email import EMAIL_MAX_LENGTH, normalize_email
from identity.managers import UserManager


class User(AbstractBaseUser, PermissionsMixin):
    """Global account. Organization membership is a separate tenancy concern."""

    class State(models.TextChoices):
        PENDING_VERIFICATION = "pending_verification", "Pending verification"
        ACTIVE = "active", "Active"
        DEACTIVATED = "deactivated", "Deactivated"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True, max_length=EMAIL_MAX_LENGTH)
    state = models.CharField(
        max_length=32,
        choices=State.choices,
        default=State.PENDING_VERIFICATION,
    )
    email_verified_at = models.DateTimeField(null=True, blank=True)
    is_staff = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    state__in=[
                        "pending_verification",
                        "active",
                        "deactivated",
                    ]
                ),
                name="identity_user_state_valid",
            ),
            models.CheckConstraint(
                condition=models.Q(email=Lower(Trim("email"))),
                name="identity_user_email_normalized",
            ),
        ]

    def __str__(self) -> str:
        return self.email

    @property
    def is_active(self) -> bool:  # type: ignore[override]
        return self.state == self.State.ACTIVE

    def clean(self) -> None:
        super().clean()
        self.email = normalize_email(self.email)

    def save(self, *args, **kwargs) -> None:  # type: ignore[no-untyped-def]
        self.email = normalize_email(self.email)
        if self.state == self.State.ACTIVE and self.email_verified_at is None:
            raise ValidationError("Active accounts must have a verified email.")
        super().save(*args, **kwargs)

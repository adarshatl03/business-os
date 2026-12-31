from __future__ import annotations

import logging
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone

from identity.email import normalize_email
from identity.models import EmailVerificationToken, PasswordResetToken, User
from identity.sessions import revoke_user_sessions
from identity.tokens import digest_token, generate_token

logger = logging.getLogger("businessos.identity")

SAFE_REGISTER_MESSAGE = "If the address can be used, a verification email will be sent."
SAFE_VERIFY_FAILURE = "The verification token is invalid or expired."
SAFE_LOGIN_FAILURE = "Invalid email or password."
SAFE_FORGOT_MESSAGE = "If an account exists, a password reset email will be sent."
SAFE_RESET_FAILURE = "The reset token is invalid or expired."
SAFE_RESET_SUCCESS = "Password updated. Sign in with the new password."


class VerificationFailed(Exception):
    pass


class LoginFailed(Exception):
    pass


class ResetFailed(Exception):
    pass


def _issue_token(user: User) -> str:
    now = timezone.now()
    EmailVerificationToken.objects.filter(user=user, used_at__isnull=True).update(used_at=now)
    raw_token = generate_token()
    EmailVerificationToken.objects.create(
        user=user,
        token_digest=digest_token(raw_token),
        expires_at=now + timedelta(seconds=settings.IDENTITY_VERIFICATION_TTL_SECONDS),
    )
    return raw_token


def _send_verification_email(user: User, raw_token: str) -> None:
    send_mail(
        subject="Verify your BusinessOS email",
        message=(
            "Use this verification token to activate your account.\n\n"
            f"{raw_token}\n\n"
            "If you did not create an account, ignore this email."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )


def register_account(*, email: str, password: str) -> None:
    normalized = normalize_email(email)
    validate_password(password, user=User(email=normalized))
    try:
        with transaction.atomic():
            user = User.objects.create_user(normalized, password)
            raw_token = _issue_token(user)
    except IntegrityError:
        User().set_password(password)
        logger.info("register ignored for existing identity")
        return
    _send_verification_email(user, raw_token)


def resend_verification(*, email: str) -> None:
    normalized = normalize_email(email)
    user = User.objects.filter(email=normalized, state=User.State.PENDING_VERIFICATION).first()
    if user is None:
        logger.info("resend ignored for ineligible identity")
        return
    with transaction.atomic():
        raw_token = _issue_token(user)
    _send_verification_email(user, raw_token)


def authenticate_account(*, request, email: str, password: str) -> User:
    try:
        normalized = normalize_email(email)
    except ValidationError as exc:
        raise LoginFailed(SAFE_LOGIN_FAILURE) from exc
    user = authenticate(request, username=normalized, password=password)
    if user is None or not user.is_active:
        User().set_password(password)
        raise LoginFailed(SAFE_LOGIN_FAILURE)
    return user


def verify_email(*, raw_token: str) -> None:
    if not isinstance(raw_token, str) or not raw_token.strip():
        raise VerificationFailed(SAFE_VERIFY_FAILURE)
    digest = digest_token(raw_token.strip())
    now = timezone.now()
    with transaction.atomic():
        token = (
            EmailVerificationToken.objects.select_for_update()
            .select_related("user")
            .filter(token_digest=digest)
            .first()
        )
        if (
            token is None
            or token.used_at is not None
            or token.expires_at <= now
            or token.user.state != User.State.PENDING_VERIFICATION
        ):
            raise VerificationFailed(SAFE_VERIFY_FAILURE)
        token.used_at = now
        token.save(update_fields=["used_at"])
        user = token.user
        user.email_verified_at = now
        user.state = User.State.ACTIVE
        user.save(update_fields=["email_verified_at", "state", "updated_at", "email"])


def _issue_reset_token(user: User) -> str:
    now = timezone.now()
    PasswordResetToken.objects.filter(user=user, used_at__isnull=True).update(used_at=now)
    raw_token = generate_token()
    PasswordResetToken.objects.create(
        user=user,
        token_digest=digest_token(raw_token),
        expires_at=now + timedelta(seconds=settings.IDENTITY_PASSWORD_RESET_TTL_SECONDS),
    )
    return raw_token


def _send_password_reset_email(user: User, raw_token: str) -> None:
    send_mail(
        subject="Reset your BusinessOS password",
        message=(
            "Use this token to reset your password.\n\n"
            f"{raw_token}\n\n"
            "If you did not request a reset, ignore this email."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )


def request_password_reset(*, email: str) -> None:
    normalized = normalize_email(email)
    user = User.objects.filter(email=normalized, state=User.State.ACTIVE).first()
    if user is None:
        User().set_password("unused-reset-placeholder")
        logger.info("password reset ignored for ineligible identity")
        return
    with transaction.atomic():
        raw_token = _issue_reset_token(user)
    _send_password_reset_email(user, raw_token)


def reset_password(*, raw_token: str, password: str) -> None:
    if not isinstance(raw_token, str) or not raw_token.strip():
        raise ResetFailed(SAFE_RESET_FAILURE)
    digest = digest_token(raw_token.strip())
    now = timezone.now()
    user: User | None = None
    with transaction.atomic():
        token = (
            PasswordResetToken.objects.select_for_update()
            .select_related("user")
            .filter(token_digest=digest)
            .first()
        )
        if (
            token is None
            or token.used_at is not None
            or token.expires_at <= now
            or token.user.state != User.State.ACTIVE
        ):
            raise ResetFailed(SAFE_RESET_FAILURE)
        user = token.user
        validate_password(password, user=user)
        user.set_password(password)
        user.save(update_fields=["password", "updated_at"])
        token.used_at = now
        token.save(update_fields=["used_at"])
        PasswordResetToken.objects.filter(user=user, used_at__isnull=True).update(used_at=now)
    if user is None:
        raise ResetFailed(SAFE_RESET_FAILURE)
    revoke_user_sessions(user)

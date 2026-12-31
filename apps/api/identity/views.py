from __future__ import annotations

from django.contrib.auth import login, logout
from django.core.exceptions import ValidationError as DjangoValidationError
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    NotAuthenticated,
    ValidationError,
)
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from identity.authentication import SessionAuthenticationWithChallenge
from identity.csrf import CsrfProtectedAPIView
from identity.email import normalize_email
from identity.mfa import (
    SAFE_MFA_FAILURE,
    MfaAlreadyEnabled,
    MfaFailed,
    complete_mfa_challenge,
    confirm_mfa_enrollment,
    issue_mfa_challenge,
    start_mfa_enrollment,
    user_requires_mfa_challenge,
)
from identity.mfa_session import mark_mfa_verified
from identity.serializers import (
    AcceptedSerializer,
    CsrfSerializer,
    ForgotPasswordSerializer,
    LoginSerializer,
    MfaConfirmResponseSerializer,
    MfaConfirmSerializer,
    MfaEnrollSerializer,
    MfaRequiredSerializer,
    MfaVerifySerializer,
    RegisterSerializer,
    ResendVerificationSerializer,
    ResetPasswordSerializer,
    ResetSerializer,
    SessionSerializer,
    VerifiedSerializer,
    VerifyEmailSerializer,
)
from identity.services import (
    SAFE_FORGOT_MESSAGE,
    SAFE_LOGIN_FAILURE,
    SAFE_REGISTER_MESSAGE,
    SAFE_RESET_FAILURE,
    SAFE_RESET_SUCCESS,
    SAFE_VERIFY_FAILURE,
    LoginFailed,
    ResetFailed,
    VerificationFailed,
    authenticate_account,
    register_account,
    request_password_reset,
    resend_verification,
    reset_password,
    verify_email,
)
from identity.sessions import revoke_user_sessions
from identity.throttle import (
    RateLimitExceeded,
    clear_login_failures,
    record_login_failure,
    throttle_forgot,
    throttle_login,
    throttle_mfa,
    throttle_register,
    throttle_resend,
    throttle_reset,
    throttle_verify,
)


class MfaAlreadyEnabledError(APIException):
    status_code = 400
    default_detail = "MFA is already enabled."
    default_code = "mfa_already_enabled"


def _request_id(request: Request) -> str:
    return getattr(request, "request_id", "")


def _session_user(user) -> dict:  # type: ignore[no-untyped-def]
    return {
        "id": user.id,
        "email": user.email,
        "state": user.state,
        "mfaEnabled": user.mfa_enabled,
        "privileged": user.is_privileged,
        "mfaEnrollmentRequired": bool(user.is_privileged and not user.mfa_enabled),
    }


def _session_response(user, request: Request) -> Response:  # type: ignore[no-untyped-def]
    return Response(
        SessionSerializer(
            {
                "status": "authenticated",
                "user": _session_user(user),
                "requestId": _request_id(request),
            }
        ).data
    )


def _client_ip(request: Request) -> str:
    forwarded = request.META.get("REMOTE_ADDR")
    return forwarded or "unknown"


def _rate_limited(exc: RateLimitExceeded, request: Request) -> Response:
    response = Response(
        {
            "error": {
                "code": "RATE_LIMITED",
                "message": "Too many requests. Try again later.",
                "requestId": _request_id(request),
            }
        },
        status=429,
    )
    response["Retry-After"] = str(exc.retry_after)
    return response


def _validation_error(exc: DjangoValidationError, *, field: str | None = None) -> ValidationError:
    if hasattr(exc, "message_dict"):
        return ValidationError(exc.message_dict)
    messages = exc.messages if hasattr(exc, "messages") else [str(exc)]
    if field is not None:
        return ValidationError({field: messages})
    return ValidationError({"non_field_errors": messages})


class RegisterView(CsrfProtectedAPIView):
    authentication_classes: list = []
    permission_classes: list = []
    serializer_class = RegisterSerializer

    @extend_schema(request=RegisterSerializer, responses={202: AcceptedSerializer})
    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        try:
            normalized = normalize_email(email)
            throttle_register(email=normalized, ip_address=_client_ip(request))
            register_account(email=normalized, password=serializer.validated_data["password"])
        except RateLimitExceeded as exc:
            return _rate_limited(exc, request)
        except DjangoValidationError as exc:
            raise _validation_error(exc, field="password") from exc
        return Response(
            AcceptedSerializer(
                {
                    "status": "accepted",
                    "message": SAFE_REGISTER_MESSAGE,
                    "requestId": _request_id(request),
                }
            ).data,
            status=202,
        )


class ResendVerificationView(CsrfProtectedAPIView):
    authentication_classes: list = []
    permission_classes: list = []
    serializer_class = ResendVerificationSerializer

    @extend_schema(request=ResendVerificationSerializer, responses={202: AcceptedSerializer})
    def post(self, request: Request) -> Response:
        serializer = ResendVerificationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            normalized = normalize_email(serializer.validated_data["email"])
            throttle_resend(email=normalized, ip_address=_client_ip(request))
            resend_verification(email=normalized)
        except RateLimitExceeded as exc:
            return _rate_limited(exc, request)
        except DjangoValidationError as exc:
            raise _validation_error(exc) from exc
        return Response(
            AcceptedSerializer(
                {
                    "status": "accepted",
                    "message": SAFE_REGISTER_MESSAGE,
                    "requestId": _request_id(request),
                }
            ).data,
            status=202,
        )


class VerifyEmailView(CsrfProtectedAPIView):
    authentication_classes: list = []
    permission_classes: list = []
    serializer_class = VerifyEmailSerializer

    @extend_schema(
        request=VerifyEmailSerializer,
        responses={
            200: VerifiedSerializer,
            400: OpenApiResponse(description="Invalid or expired token"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = VerifyEmailSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            throttle_verify(ip_address=_client_ip(request))
            verify_email(raw_token=serializer.validated_data["token"])
        except RateLimitExceeded as exc:
            return _rate_limited(exc, request)
        except VerificationFailed as exc:
            raise ValidationError({"token": [str(exc) or SAFE_VERIFY_FAILURE]}) from exc
        return Response(
            VerifiedSerializer({"status": "verified", "requestId": _request_id(request)}).data
        )


class CsrfView(APIView):
    authentication_classes: list = []
    permission_classes: list = []
    serializer_class = CsrfSerializer

    @method_decorator(ensure_csrf_cookie)
    @extend_schema(responses={200: CsrfSerializer})
    def get(self, request: Request) -> Response:
        return Response(
            CsrfSerializer(
                {"csrfToken": get_token(request), "requestId": _request_id(request)}
            ).data
        )


class LoginView(CsrfProtectedAPIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes: list = []
    serializer_class = LoginSerializer

    @extend_schema(
        request=LoginSerializer,
        responses={
            200: SessionSerializer,
            401: OpenApiResponse(description="Invalid credentials"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        try:
            normalized = normalize_email(email)
            throttle_login(email=normalized, ip_address=_client_ip(request))
            user = authenticate_account(
                request=request,
                email=normalized,
                password=serializer.validated_data["password"],
            )
        except RateLimitExceeded as exc:
            return _rate_limited(exc, request)
        except DjangoValidationError:
            raise AuthenticationFailed(SAFE_LOGIN_FAILURE) from None
        except LoginFailed as exc:
            try:
                record_login_failure(email=normalized)
            except RateLimitExceeded as rate_exc:
                return _rate_limited(rate_exc, request)
            raise AuthenticationFailed(str(exc) or SAFE_LOGIN_FAILURE) from exc
        clear_login_failures(email=normalized)
        if user_requires_mfa_challenge(user):
            challenge = issue_mfa_challenge(user)
            return Response(
                MfaRequiredSerializer(
                    {
                        "status": "mfa_required",
                        "challenge": challenge,
                        "requestId": _request_id(request),
                    }
                ).data
            )
        login(request, user)
        mark_mfa_verified(request)
        return _session_response(user, request)


class LogoutView(CsrfProtectedAPIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = SessionSerializer

    @extend_schema(responses={204: OpenApiResponse(description="Logged out")})
    def post(self, request: Request) -> Response:
        if not request.user.is_authenticated:
            raise NotAuthenticated("Authentication required.")
        logout(request)
        return Response(status=204)


class LogoutAllView(CsrfProtectedAPIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = SessionSerializer

    @extend_schema(responses={204: OpenApiResponse(description="All sessions logged out")})
    def post(self, request: Request) -> Response:
        if not request.user.is_authenticated or not request.user.is_active:
            raise NotAuthenticated("Authentication required.")
        user = request.user
        logout(request)
        revoke_user_sessions(user)
        return Response(status=204)


class MeView(APIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = SessionSerializer

    @extend_schema(
        responses={200: SessionSerializer, 401: OpenApiResponse(description="No session")}
    )
    def get(self, request: Request) -> Response:
        user = request.user
        if not user.is_authenticated or not user.is_active:
            raise NotAuthenticated("Authentication required.")
        return _session_response(user, request)


class MfaVerifyView(CsrfProtectedAPIView):
    authentication_classes: list = []
    permission_classes: list = []
    serializer_class = MfaVerifySerializer

    @extend_schema(
        request=MfaVerifySerializer,
        responses={
            200: SessionSerializer,
            400: OpenApiResponse(description="Invalid MFA code"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = MfaVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            throttle_mfa(ip_address=_client_ip(request))
            user = complete_mfa_challenge(
                raw_challenge=serializer.validated_data["challenge"],
                code=serializer.validated_data["code"],
            )
        except RateLimitExceeded as exc:
            return _rate_limited(exc, request)
        except MfaFailed as exc:
            raise ValidationError({"code": [str(exc) or SAFE_MFA_FAILURE]}) from exc
        login(request, user)
        mark_mfa_verified(request)
        return _session_response(user, request)


class MfaEnrollView(CsrfProtectedAPIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = MfaEnrollSerializer

    @extend_schema(
        responses={
            200: MfaEnrollSerializer,
            400: OpenApiResponse(description="MFA is already enabled"),
        }
    )
    def post(self, request: Request) -> Response:
        if not request.user.is_authenticated or not request.user.is_active:
            raise NotAuthenticated("Authentication required.")
        try:
            enrollment = start_mfa_enrollment(request.user)
        except MfaAlreadyEnabled as exc:
            raise MfaAlreadyEnabledError() from exc
        return Response(MfaEnrollSerializer({**enrollment, "requestId": _request_id(request)}).data)


class MfaConfirmView(CsrfProtectedAPIView):
    authentication_classes = [SessionAuthenticationWithChallenge]
    permission_classes = [IsAuthenticated]
    serializer_class = MfaConfirmSerializer

    @extend_schema(
        request=MfaConfirmSerializer,
        responses={
            200: MfaConfirmResponseSerializer,
            400: OpenApiResponse(description="Invalid MFA code or MFA already enabled"),
        },
    )
    def post(self, request: Request) -> Response:
        if not request.user.is_authenticated or not request.user.is_active:
            raise NotAuthenticated("Authentication required.")
        serializer = MfaConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            throttle_mfa(ip_address=_client_ip(request))
            recovery_codes = confirm_mfa_enrollment(
                user=request.user, code=serializer.validated_data["code"]
            )
        except RateLimitExceeded as exc:
            return _rate_limited(exc, request)
        except MfaAlreadyEnabled as exc:
            raise MfaAlreadyEnabledError() from exc
        except MfaFailed as exc:
            raise ValidationError({"code": [str(exc) or SAFE_MFA_FAILURE]}) from exc
        return Response(
            MfaConfirmResponseSerializer(
                {
                    "status": "mfa_enabled",
                    "recoveryCodes": recovery_codes,
                    "requestId": _request_id(request),
                }
            ).data
        )


class ForgotPasswordView(CsrfProtectedAPIView):
    authentication_classes: list = []
    permission_classes: list = []
    serializer_class = ForgotPasswordSerializer

    @extend_schema(request=ForgotPasswordSerializer, responses={202: AcceptedSerializer})
    def post(self, request: Request) -> Response:
        serializer = ForgotPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            normalized = normalize_email(serializer.validated_data["email"])
            throttle_forgot(email=normalized, ip_address=_client_ip(request))
            request_password_reset(email=normalized)
        except RateLimitExceeded as exc:
            return _rate_limited(exc, request)
        except DjangoValidationError as exc:
            raise _validation_error(exc) from exc
        return Response(
            AcceptedSerializer(
                {
                    "status": "accepted",
                    "message": SAFE_FORGOT_MESSAGE,
                    "requestId": _request_id(request),
                }
            ).data,
            status=202,
        )


class ResetPasswordView(CsrfProtectedAPIView):
    authentication_classes: list = []
    permission_classes: list = []
    serializer_class = ResetPasswordSerializer

    @extend_schema(
        request=ResetPasswordSerializer,
        responses={
            200: ResetSerializer,
            400: OpenApiResponse(description="Invalid token or password"),
        },
    )
    def post(self, request: Request) -> Response:
        serializer = ResetPasswordSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            throttle_reset(ip_address=_client_ip(request))
            reset_password(
                raw_token=serializer.validated_data["token"],
                password=serializer.validated_data["password"],
            )
        except RateLimitExceeded as exc:
            return _rate_limited(exc, request)
        except ResetFailed as exc:
            raise ValidationError({"token": [str(exc) or SAFE_RESET_FAILURE]}) from exc
        except DjangoValidationError as exc:
            raise _validation_error(exc, field="password") from exc
        return Response(
            ResetSerializer(
                {
                    "status": "reset",
                    "message": SAFE_RESET_SUCCESS,
                    "requestId": _request_id(request),
                }
            ).data
        )

from django.urls import path

from identity.views import (
    CsrfView,
    ForgotPasswordView,
    LoginView,
    LogoutAllView,
    LogoutView,
    MeView,
    MfaConfirmView,
    MfaEnrollView,
    MfaVerifyView,
    RegisterView,
    ResendVerificationView,
    ResetPasswordView,
    VerifyEmailView,
)

urlpatterns = [
    path("auth/csrf", CsrfView.as_view(), name="auth-csrf"),
    path("auth/register", RegisterView.as_view(), name="auth-register"),
    path("auth/verify-email", VerifyEmailView.as_view(), name="auth-verify-email"),
    path(
        "auth/resend-verification",
        ResendVerificationView.as_view(),
        name="auth-resend-verification",
    ),
    path("auth/login", LoginView.as_view(), name="auth-login"),
    path("auth/logout", LogoutView.as_view(), name="auth-logout"),
    path("auth/logout-all", LogoutAllView.as_view(), name="auth-logout-all"),
    path("auth/me", MeView.as_view(), name="auth-me"),
    path("auth/mfa/verify", MfaVerifyView.as_view(), name="auth-mfa-verify"),
    path("auth/mfa/enroll", MfaEnrollView.as_view(), name="auth-mfa-enroll"),
    path("auth/mfa/confirm", MfaConfirmView.as_view(), name="auth-mfa-confirm"),
    path("auth/password/forgot", ForgotPasswordView.as_view(), name="auth-password-forgot"),
    path("auth/password/reset", ResetPasswordView.as_view(), name="auth-password-reset"),
]

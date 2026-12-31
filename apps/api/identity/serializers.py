from rest_framework import serializers


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class ResendVerificationSerializer(serializers.Serializer):
    email = serializers.EmailField()


class VerifyEmailSerializer(serializers.Serializer):
    token = serializers.CharField()


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class CsrfSerializer(serializers.Serializer):
    csrfToken = serializers.CharField()
    requestId = serializers.CharField(allow_blank=True)


class SessionUserSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    email = serializers.EmailField()
    state = serializers.CharField()
    mfaEnabled = serializers.BooleanField()
    privileged = serializers.BooleanField()
    mfaEnrollmentRequired = serializers.BooleanField()


class SessionSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["authenticated"])
    user = SessionUserSerializer()
    requestId = serializers.CharField(allow_blank=True)


class MfaRequiredSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["mfa_required"])
    challenge = serializers.CharField()
    requestId = serializers.CharField(allow_blank=True)


class MfaVerifySerializer(serializers.Serializer):
    challenge = serializers.CharField()
    code = serializers.CharField()


class MfaConfirmSerializer(serializers.Serializer):
    code = serializers.CharField()


class MfaEnrollSerializer(serializers.Serializer):
    secret = serializers.CharField()
    otpauthUrl = serializers.CharField()
    requestId = serializers.CharField(allow_blank=True)


class MfaConfirmResponseSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["mfa_enabled"])
    recoveryCodes = serializers.ListField(child=serializers.CharField())
    requestId = serializers.CharField(allow_blank=True)


class AcceptedSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["accepted"])
    message = serializers.CharField()
    requestId = serializers.CharField(allow_blank=True)


class VerifiedSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["verified"])
    requestId = serializers.CharField(allow_blank=True)


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()


class ResetPasswordSerializer(serializers.Serializer):
    token = serializers.CharField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)


class ResetSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["reset"])
    message = serializers.CharField()
    requestId = serializers.CharField(allow_blank=True)

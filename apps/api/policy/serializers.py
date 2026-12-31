from rest_framework import serializers


class SupportGrantRequestSerializer(serializers.Serializer):
    reason = serializers.CharField(max_length=255)
    scope = serializers.ChoiceField(choices=["members", "records"])
    durationMinutes = serializers.IntegerField(min_value=5, max_value=120)
    password = serializers.CharField()
    totpCode = serializers.CharField(required=False, allow_blank=True)


class SupportGrantApproveSerializer(serializers.Serializer):
    password = serializers.CharField()
    totpCode = serializers.CharField(required=False, allow_blank=True)


class SupportGrantSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    operatorId = serializers.UUIDField()
    reason = serializers.CharField()
    scope = serializers.CharField()
    status = serializers.CharField()
    durationMinutes = serializers.IntegerField()
    expiresAt = serializers.DateTimeField(allow_null=True)


class SupportGrantResponseSerializer(serializers.Serializer):
    grant = SupportGrantSerializer()
    requestId = serializers.CharField(allow_blank=True)


class SupportGrantListSerializer(serializers.Serializer):
    grants = SupportGrantSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class SupportMemberSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    email = serializers.EmailField()
    role = serializers.CharField()
    status = serializers.CharField()


class SupportViewSerializer(serializers.Serializer):
    organizationId = serializers.UUIDField()
    grantId = serializers.UUIDField()
    scope = serializers.CharField()
    members = SupportMemberSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class RoleSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    key = serializers.CharField()
    name = serializers.CharField()
    isSystem = serializers.BooleanField()


class RoleListSerializer(serializers.Serializer):
    roles = RoleSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class MembershipRoleListSerializer(serializers.Serializer):
    membershipId = serializers.UUIDField()
    roles = RoleSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class MembershipRoleAssignSerializer(serializers.Serializer):
    roleKey = serializers.CharField(max_length=32)

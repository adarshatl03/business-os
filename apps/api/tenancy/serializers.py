from rest_framework import serializers


class OrganizationCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    slug = serializers.CharField(max_length=63)
    timezone = serializers.CharField(max_length=64, required=False, default="UTC")


class OrganizationSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    slug = serializers.CharField()
    name = serializers.CharField()
    timezone = serializers.CharField()
    status = serializers.CharField()
    policyRevision = serializers.IntegerField()
    lastMetadataExportedAt = serializers.DateTimeField(allow_null=True)
    pendingDeletionRequestId = serializers.UUIDField(allow_null=True)


class OrganizationResponseSerializer(serializers.Serializer):
    organization = OrganizationSerializer()
    requestId = serializers.CharField(allow_blank=True)


class OrganizationListSerializer(serializers.Serializer):
    organizations = OrganizationSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class InvitationCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(choices=["owner", "member"], required=False, default="member")


class InvitationSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    email = serializers.EmailField()
    role = serializers.CharField()
    status = serializers.CharField()
    expiresAt = serializers.DateTimeField()


class InvitationResponseSerializer(serializers.Serializer):
    invitation = InvitationSerializer()
    requestId = serializers.CharField(allow_blank=True)


class InvitationListSerializer(serializers.Serializer):
    invitations = InvitationSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class InvitationAcceptSerializer(serializers.Serializer):
    token = serializers.CharField()


class MembershipSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    organizationId = serializers.UUIDField()
    role = serializers.CharField()
    status = serializers.CharField()


class MembershipResponseSerializer(serializers.Serializer):
    membership = MembershipSerializer()
    requestId = serializers.CharField(allow_blank=True)


class CurrentOrganizationSerializer(serializers.Serializer):
    organization = OrganizationSerializer()
    membership = MembershipSerializer()
    requestId = serializers.CharField(allow_blank=True)


class OrganizationUpdateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120, required=False)
    timezone = serializers.CharField(max_length=64, required=False)


class MemberSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    email = serializers.EmailField()
    role = serializers.CharField()
    status = serializers.CharField()


class MemberListSerializer(serializers.Serializer):
    members = MemberSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class MemberRoleSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=["owner", "member"])


class MemberResponseSerializer(serializers.Serializer):
    member = MemberSerializer()
    requestId = serializers.CharField(allow_blank=True)


class TransferOwnerSerializer(serializers.Serializer):
    membershipId = serializers.UUIDField()
    password = serializers.CharField()
    totpCode = serializers.CharField(required=False, allow_blank=True)


class TransferOwnerResponseSerializer(serializers.Serializer):
    previousOwner = MemberSerializer()
    owner = MemberSerializer()
    requestId = serializers.CharField(allow_blank=True)


class OrganizationLifecycleSerializer(serializers.Serializer):
    password = serializers.CharField()
    totpCode = serializers.CharField(required=False, allow_blank=True)


class WorkspaceSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    isDefault = serializers.BooleanField()


class OrganizationExportSerializer(serializers.Serializer):
    organization = OrganizationSerializer()
    workspaces = WorkspaceSerializer(many=True)
    members = MemberSerializer(many=True)
    invitations = InvitationSerializer(many=True)
    scope = serializers.DictField()
    records = serializers.ListField(child=serializers.DictField())
    schemaVersions = serializers.ListField(child=serializers.DictField())
    files = serializers.ListField(child=serializers.DictField())
    attachments = serializers.ListField(child=serializers.DictField())
    truncated = serializers.BooleanField()
    requestId = serializers.CharField(allow_blank=True)


class DeletionRequestSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    organizationId = serializers.UUIDField()
    status = serializers.CharField()
    createdAt = serializers.DateTimeField()


class DeletionRequestResponseSerializer(serializers.Serializer):
    deletionRequest = DeletionRequestSerializer()
    organization = OrganizationSerializer()
    requestId = serializers.CharField(allow_blank=True)

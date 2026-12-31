from rest_framework import serializers


class ApplicationSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    organizationId = serializers.UUIDField()
    workspaceId = serializers.UUIDField()
    name = serializers.CharField()
    slug = serializers.SlugField()
    description = serializers.CharField(allow_blank=True)
    icon = serializers.CharField(allow_blank=True)
    status = serializers.CharField()
    draftRevision = serializers.IntegerField()
    activeVersionId = serializers.UUIDField(allow_null=True)


class ApplicationCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    slug = serializers.SlugField(max_length=63, required=False, allow_blank=False)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    icon = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")


class ApplicationUpdateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    name = serializers.CharField(max_length=120, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    icon = serializers.CharField(max_length=64, required=False, allow_blank=True)

    def validate(self, attrs: dict) -> dict:
        if not any(field in attrs for field in ("name", "description", "icon")):
            raise serializers.ValidationError("Provide a name, description or icon to update.")
        return attrs


class ApplicationResponseSerializer(serializers.Serializer):
    application = ApplicationSerializer()
    requestId = serializers.CharField(allow_blank=True)


class ApplicationListSerializer(serializers.Serializer):
    applications = ApplicationSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class NavigationItemSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    applicationId = serializers.UUIDField()
    label = serializers.CharField()
    sortOrder = serializers.IntegerField()
    targetEntityId = serializers.UUIDField(allow_null=True)
    targetViewId = serializers.UUIDField(allow_null=True)


class NavigationItemCreateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    label = serializers.CharField(max_length=120)
    sortOrder = serializers.IntegerField(min_value=0, required=False)
    targetEntityId = serializers.UUIDField(required=False, allow_null=True)
    targetViewId = serializers.UUIDField(required=False, allow_null=True)


class NavigationItemUpdateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    label = serializers.CharField(max_length=120, required=False)
    sortOrder = serializers.IntegerField(min_value=0, required=False)
    targetEntityId = serializers.UUIDField(required=False, allow_null=True)
    targetViewId = serializers.UUIDField(required=False, allow_null=True)

    def validate(self, attrs: dict) -> dict:
        if not any(
            field in attrs for field in ("label", "sortOrder", "targetEntityId", "targetViewId")
        ):
            raise serializers.ValidationError(
                "Provide a label, order or entity/view reference to update."
            )
        return attrs


class NavigationReorderSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    itemIds = serializers.ListField(child=serializers.UUIDField(), allow_empty=True)


class NavigationDeleteSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)


class NavigationListSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    items = NavigationItemSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class NavigationItemResponseSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    item = NavigationItemSerializer()
    requestId = serializers.CharField(allow_blank=True)


class NavigationDeleteResponseSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    requestId = serializers.CharField(allow_blank=True)

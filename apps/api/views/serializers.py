from rest_framework import serializers


class RuntimeViewColumnSerializer(serializers.Serializer):
    fieldId = serializers.UUIDField()
    label = serializers.CharField(allow_blank=True)


class RuntimeViewSortSerializer(serializers.Serializer):
    fieldId = serializers.UUIDField()
    direction = serializers.ChoiceField(choices=("asc", "desc"))


class RuntimeViewFormsSerializer(serializers.Serializer):
    create = serializers.UUIDField(allow_null=True)
    edit = serializers.UUIDField(allow_null=True)
    view = serializers.UUIDField(allow_null=True)


class RuntimeViewSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    applicationVersionId = serializers.UUIDField()
    viewId = serializers.UUIDField()
    viewVersionId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    name = serializers.CharField()
    kind = serializers.CharField()
    columns = RuntimeViewColumnSerializer(many=True)
    sort = RuntimeViewSortSerializer(many=True)
    filter = serializers.JSONField(allow_null=True)
    actions = serializers.ListField(child=serializers.CharField())
    forms = RuntimeViewFormsSerializer()
    requestId = serializers.CharField(allow_blank=True)


class ViewSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    organizationId = serializers.UUIDField()
    applicationId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    name = serializers.CharField()
    alias = serializers.SlugField()
    status = serializers.CharField()
    draftRevision = serializers.IntegerField()
    draftDefinition = serializers.JSONField()
    activeVersionId = serializers.UUIDField(allow_null=True)


class ViewFormRefSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    alias = serializers.SlugField()


class ViewListSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    entityDraftRevision = serializers.IntegerField()
    views = ViewSerializer(many=True)
    forms = ViewFormRefSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class ViewResponseSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    entityDraftRevision = serializers.IntegerField()
    view = ViewSerializer()
    requestId = serializers.CharField(allow_blank=True)


class ViewCreateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    name = serializers.CharField(max_length=120)
    alias = serializers.SlugField(required=False, allow_blank=False)


class ViewDraftUpdateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    definition = serializers.JSONField()


class ViewPreviewFieldSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    label = serializers.CharField()
    fieldType = serializers.CharField()
    configuration = serializers.DictField()
    options = serializers.ListField(child=serializers.DictField())


class ViewPreviewRowSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    data = serializers.DictField()


class ViewPreviewSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    applicationDraftRevision = serializers.IntegerField()
    viewId = serializers.UUIDField()
    viewDraftRevision = serializers.IntegerField()
    entityId = serializers.UUIDField()
    source = serializers.CharField()
    liveRecords = serializers.BooleanField()
    definition = serializers.JSONField()
    fields = ViewPreviewFieldSerializer(many=True)
    rows = ViewPreviewRowSerializer(many=True)
    lookups = serializers.DictField()
    requestId = serializers.CharField(allow_blank=True)

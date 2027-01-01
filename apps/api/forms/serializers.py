from rest_framework import serializers


class FormSerializer(serializers.Serializer):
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


class FormListSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    entityDraftRevision = serializers.IntegerField()
    forms = FormSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class FormResponseSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    entityDraftRevision = serializers.IntegerField()
    form = FormSerializer()
    requestId = serializers.CharField(allow_blank=True)


class FormCreateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    name = serializers.CharField(max_length=120)
    alias = serializers.SlugField(required=False, allow_blank=False)


class FormDraftUpdateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    definition = serializers.JSONField()


class FormSelectionSerializer(serializers.Serializer):
    formatVersion = serializers.IntegerField()
    actions = serializers.DictField()
    views = serializers.ListField(child=serializers.DictField())


class FormSelectionResponseSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    entityDraftRevision = serializers.IntegerField()
    selection = FormSelectionSerializer()
    requestId = serializers.CharField(allow_blank=True)


class FormSelectionUpdateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    selection = serializers.JSONField()


class PublishedFormSelectionSerializer(serializers.Serializer):
    entityId = serializers.UUIDField()
    applicationId = serializers.UUIDField()
    selection = FormSelectionSerializer()
    requestId = serializers.CharField(allow_blank=True)


class FormRuntimeFieldSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    label = serializers.CharField()
    fieldType = serializers.CharField()
    required = serializers.BooleanField()
    readOnly = serializers.BooleanField()
    access = serializers.CharField()
    options = serializers.ListField(child=serializers.DictField())
    validation = serializers.ListField(child=serializers.DictField(), required=False)
    configuration = serializers.DictField(required=False)


class FormRuntimeSerializer(serializers.Serializer):
    formId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    applicationId = serializers.UUIDField()
    formVersionId = serializers.UUIDField(allow_null=True)
    schemaVersionId = serializers.UUIDField(allow_null=True)
    source = serializers.CharField()
    mode = serializers.CharField()
    modes = serializers.ListField(child=serializers.CharField())
    name = serializers.CharField()
    layout = serializers.ListField()
    fields = FormRuntimeFieldSerializer(many=True)
    values = serializers.DictField()
    lookups = serializers.DictField(required=False)
    recordId = serializers.UUIDField(allow_null=True)
    recordVersion = serializers.IntegerField(allow_null=True)
    requestId = serializers.CharField(allow_blank=True)

from rest_framework import serializers

from entities.models import FIELD_TYPES


class FieldOptionSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    fieldId = serializers.UUIDField()
    label = serializers.CharField()
    sortOrder = serializers.IntegerField()
    status = serializers.CharField()


class EntityFieldSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    organizationId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    alias = serializers.SlugField()
    label = serializers.CharField()
    description = serializers.CharField(allow_blank=True)
    fieldType = serializers.CharField()
    required = serializers.BooleanField()
    unique = serializers.BooleanField()
    readOnly = serializers.BooleanField()
    searchable = serializers.BooleanField()
    indexed = serializers.BooleanField()
    defaultValue = serializers.JSONField(allow_null=True)
    validation = serializers.JSONField()
    configuration = serializers.JSONField()
    status = serializers.CharField()
    sortOrder = serializers.IntegerField()
    options = FieldOptionSerializer(many=True)


class EntityFieldCreateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    label = serializers.CharField(max_length=120)
    fieldType = serializers.ChoiceField(
        choices=[item for item in FIELD_TYPES if item != "attachment"]
    )
    alias = serializers.SlugField(max_length=63, required=False, allow_blank=False)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    required = serializers.BooleanField(required=False, default=False)
    unique = serializers.BooleanField(required=False, default=False)
    readOnly = serializers.BooleanField(required=False, default=False)
    searchable = serializers.BooleanField(required=False, default=False)
    indexed = serializers.BooleanField(required=False, default=False)
    defaultValue = serializers.JSONField(required=False, allow_null=True, default=None)
    validation = serializers.ListField(required=False, default=list)
    configuration = serializers.DictField(required=False, default=dict)


class EntityFieldUpdateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    label = serializers.CharField(max_length=120, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    required = serializers.BooleanField(required=False)
    unique = serializers.BooleanField(required=False)
    readOnly = serializers.BooleanField(required=False)
    searchable = serializers.BooleanField(required=False)
    indexed = serializers.BooleanField(required=False)
    defaultValue = serializers.JSONField(required=False, allow_null=True)
    validation = serializers.ListField(required=False)
    configuration = serializers.DictField(required=False)
    status = serializers.ChoiceField(choices=["active", "deprecated"], required=False)

    def to_internal_value(self, data):
        if isinstance(data, dict):
            restricted = {
                key: "This property cannot be changed after create."
                for key in ("alias", "fieldType")
                if key in data
            }
            if restricted:
                raise serializers.ValidationError(restricted)
        return super().to_internal_value(data)

    def validate(self, attrs: dict) -> dict:
        if not any(
            field in attrs
            for field in (
                "label",
                "description",
                "required",
                "unique",
                "readOnly",
                "searchable",
                "indexed",
                "defaultValue",
                "validation",
                "configuration",
                "status",
            )
        ):
            raise serializers.ValidationError("Provide at least one field property to update.")
        return attrs


class EntityFieldReorderSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    fieldIds = serializers.ListField(child=serializers.UUIDField(), allow_empty=True)


class EntityFieldListSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    entityDraftRevision = serializers.IntegerField()
    fields = EntityFieldSerializer(many=True)
    archivedFields = EntityFieldSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class EntityFieldArchiveSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)


class EntityFieldResponseSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    entityDraftRevision = serializers.IntegerField()
    field = EntityFieldSerializer()
    requestId = serializers.CharField(allow_blank=True)


class FieldOptionCreateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    label = serializers.CharField(max_length=120)


class FieldOptionUpdateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    label = serializers.CharField(max_length=120)


class FieldOptionArchiveSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)


class FieldOptionReorderSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    optionIds = serializers.ListField(child=serializers.UUIDField(), allow_empty=True)


class FieldOptionListSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    fieldId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    entityDraftRevision = serializers.IntegerField()
    options = FieldOptionSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class FieldOptionResponseSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    fieldId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    entityDraftRevision = serializers.IntegerField()
    option = FieldOptionSerializer()
    requestId = serializers.CharField(allow_blank=True)


class FieldDependencyRuleSerializer(serializers.Serializer):
    fieldId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    alias = serializers.CharField()


class FieldDependencyPermissionSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    roleKey = serializers.CharField()
    access = serializers.CharField()


class FieldDependencyLookupLinkSerializer(serializers.Serializer):
    id = serializers.UUIDField()


class FieldDependencySavedFilterSerializer(serializers.Serializer):
    id = serializers.UUIDField()


class FieldDependenciesSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    fieldId = serializers.UUIDField()
    referenced = serializers.BooleanField()
    canArchive = serializers.BooleanField()
    rules = FieldDependencyRuleSerializer(many=True)
    permissions = FieldDependencyPermissionSerializer(many=True)
    lookupLinks = FieldDependencyLookupLinkSerializer(many=True)
    savedFilters = FieldDependencySavedFilterSerializer(many=True)
    forms = serializers.ListField(child=serializers.DictField(), allow_empty=True)
    views = serializers.ListField(child=serializers.DictField(), allow_empty=True)
    workflows = serializers.ListField(child=serializers.DictField(), allow_empty=True)
    templates = serializers.ListField(child=serializers.DictField(), allow_empty=True)
    requestId = serializers.CharField(allow_blank=True)

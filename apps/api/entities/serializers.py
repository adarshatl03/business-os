from rest_framework import serializers


class EntitySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    organizationId = serializers.UUIDField()
    applicationId = serializers.UUIDField()
    name = serializers.CharField()
    alias = serializers.SlugField()
    status = serializers.CharField()
    draftRevision = serializers.IntegerField()
    activeVersionId = serializers.UUIDField(allow_null=True)


class EntityCreateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    name = serializers.CharField(max_length=120)
    alias = serializers.SlugField(max_length=63, required=False, allow_blank=False)


class EntityUpdateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    name = serializers.CharField(max_length=120)


class EntityDetachSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)


class EntityListSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    entities = EntitySerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class EntityResponseSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    entity = EntitySerializer()
    requestId = serializers.CharField(allow_blank=True)


class EntityDetachResponseSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    requestId = serializers.CharField(allow_blank=True)


class EntityDependencyFieldSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    alias = serializers.CharField()
    status = serializers.CharField()


class EntityDependencyNavigationSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    label = serializers.CharField()
    sortOrder = serializers.IntegerField()


class EntityDependenciesSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    entityId = serializers.UUIDField()
    navigationItems = EntityDependencyNavigationSerializer(many=True)
    fields = EntityDependencyFieldSerializer(many=True)
    forms = serializers.ListField(child=serializers.DictField(), allow_empty=True)
    views = serializers.ListField(child=serializers.DictField(), allow_empty=True)
    workflows = serializers.ListField(child=serializers.DictField(), allow_empty=True)
    canDetach = serializers.BooleanField()
    requestId = serializers.CharField(allow_blank=True)

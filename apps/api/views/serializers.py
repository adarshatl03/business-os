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

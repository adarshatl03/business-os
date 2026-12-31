from rest_framework import serializers


class RecordDataSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    organizationId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    schemaVersionId = serializers.UUIDField()
    recordVersion = serializers.IntegerField()
    data = serializers.DictField()
    lookups = serializers.DictField()
    createdById = serializers.UUIDField(allow_null=True)
    updatedById = serializers.UUIDField(allow_null=True)
    createdAt = serializers.DateTimeField()
    updatedAt = serializers.DateTimeField()


class RecordCreateSerializer(serializers.Serializer):
    schemaVersionId = serializers.UUIDField()
    data = serializers.DictField()


class RecordUpdateSerializer(serializers.Serializer):
    schemaVersionId = serializers.UUIDField()
    expectedRecordVersion = serializers.IntegerField(min_value=1, required=False)
    changes = serializers.DictField()
    unsetFieldIds = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        allow_empty=True,
    )


class RecordDeleteSerializer(serializers.Serializer):
    expectedRecordVersion = serializers.IntegerField(min_value=1, required=False)


class RecordRestoreSerializer(serializers.Serializer):
    expectedRecordVersion = serializers.IntegerField(min_value=1, required=False)


class RecordDeletedDataSerializer(RecordDataSerializer):
    deletedAt = serializers.DateTimeField()


class RecordResponseSerializer(serializers.Serializer):
    record = RecordDataSerializer()
    requestId = serializers.CharField(allow_blank=True)


class RecordListSerializer(serializers.Serializer):
    entityId = serializers.UUIDField()
    items = RecordDataSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class RecordDeletedListSerializer(serializers.Serializer):
    entityId = serializers.UUIDField()
    items = RecordDeletedDataSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class RecordHistoryItemSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    recordId = serializers.UUIDField()
    recordVersion = serializers.IntegerField()
    schemaVersionId = serializers.UUIDField()
    event = serializers.CharField()
    snapshot = serializers.DictField()
    diff = serializers.DictField()
    actorId = serializers.UUIDField(allow_null=True)
    auditEventId = serializers.UUIDField(allow_null=True)
    createdAt = serializers.DateTimeField()


class RecordHistorySerializer(serializers.Serializer):
    recordId = serializers.UUIDField()
    items = RecordHistoryItemSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)

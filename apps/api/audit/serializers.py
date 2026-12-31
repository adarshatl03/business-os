from rest_framework import serializers


class AuditEventSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    actorId = serializers.UUIDField(allow_null=True)
    targetType = serializers.CharField()
    targetId = serializers.UUIDField()
    event = serializers.CharField()
    occurredAt = serializers.DateTimeField()
    requestId = serializers.CharField()
    before = serializers.DictField()
    after = serializers.DictField()
    reason = serializers.CharField(allow_blank=True)


class AuditEventListSerializer(serializers.Serializer):
    events = AuditEventSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)

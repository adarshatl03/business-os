from rest_framework import serializers


class HealthSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["ok"])
    service = serializers.CharField()
    requestId = serializers.CharField(allow_blank=True)


class ReadySerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["ready", "unavailable"])
    service = serializers.CharField()
    database = serializers.ChoiceField(choices=["ok", "unavailable"])
    requestId = serializers.CharField(allow_blank=True)

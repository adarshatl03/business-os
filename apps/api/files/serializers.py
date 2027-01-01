from rest_framework import serializers

from files.models import StoredFile


class FileUploadInitiateSerializer(serializers.Serializer):
    filename = serializers.CharField(max_length=255)
    contentType = serializers.CharField(max_length=127)
    sizeBytes = serializers.IntegerField(min_value=1)
    classification = serializers.ChoiceField(
        choices=StoredFile.Classification.choices,
        required=False,
        default=StoredFile.Classification.STANDARD,
    )


class FileUploadInitiateResponseSerializer(serializers.Serializer):
    fileId = serializers.UUIDField()
    status = serializers.CharField()
    uploadUrl = serializers.URLField()
    uploadHeaders = serializers.DictField(child=serializers.CharField())
    expiresAt = serializers.DateTimeField()
    requestId = serializers.CharField()


class FileUploadFinalizeResponseSerializer(serializers.Serializer):
    fileId = serializers.UUIDField()
    status = serializers.CharField()
    scanStatus = serializers.CharField()
    sizeBytes = serializers.IntegerField()
    checksum = serializers.CharField()
    requestId = serializers.CharField()

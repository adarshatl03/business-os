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


class RecordAttachmentLinkSerializer(serializers.Serializer):
    fieldId = serializers.UUIDField()
    fileId = serializers.UUIDField()
    expectedRecordVersion = serializers.IntegerField(min_value=1, required=False)


class RecordAttachmentUnlinkSerializer(serializers.Serializer):
    expectedRecordVersion = serializers.IntegerField(min_value=1, required=False)


class RecordAttachmentSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    recordId = serializers.UUIDField()
    fieldId = serializers.UUIDField()
    fileId = serializers.UUIDField()
    filename = serializers.CharField()
    contentType = serializers.CharField()
    sizeBytes = serializers.IntegerField()
    createdAt = serializers.DateTimeField()


class RecordAttachmentListSerializer(serializers.Serializer):
    recordId = serializers.UUIDField()
    recordVersion = serializers.IntegerField()
    items = RecordAttachmentSerializer(many=True)
    requestId = serializers.CharField()


class RecordAttachmentLinkResponseSerializer(serializers.Serializer):
    attachment = RecordAttachmentSerializer()
    recordVersion = serializers.IntegerField()
    requestId = serializers.CharField()


class RecordAttachmentUnlinkResponseSerializer(serializers.Serializer):
    recordId = serializers.UUIDField()
    recordVersion = serializers.IntegerField()
    requestId = serializers.CharField()


class FileMetadataResponseSerializer(serializers.Serializer):
    fileId = serializers.UUIDField()
    filename = serializers.CharField()
    contentType = serializers.CharField()
    sizeBytes = serializers.IntegerField()
    status = serializers.CharField()
    scanStatus = serializers.CharField()
    checksum = serializers.CharField(allow_blank=True)
    classification = serializers.CharField()
    requestId = serializers.CharField()


class FileDownloadResponseSerializer(serializers.Serializer):
    fileId = serializers.UUIDField()
    downloadUrl = serializers.URLField()
    downloadOrigin = serializers.URLField()
    expiresAt = serializers.DateTimeField()
    requestId = serializers.CharField()

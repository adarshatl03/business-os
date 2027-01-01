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


class RecordBulkItemSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    recordVersion = serializers.IntegerField(min_value=1)


class RecordBulkDeleteSerializer(serializers.Serializer):
    records = RecordBulkItemSerializer(many=True)


class RecordBulkResultSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    status = serializers.CharField()
    code = serializers.CharField(required=False)
    message = serializers.CharField(required=False)


class SavedFilterCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    query = serializers.DictField()


class SavedFilterSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    entityId = serializers.UUIDField()
    name = serializers.CharField()
    formatVersion = serializers.IntegerField()
    schemaVersionId = serializers.UUIDField()
    query = serializers.DictField()
    createdAt = serializers.DateTimeField()
    updatedAt = serializers.DateTimeField()


class SavedFilterListSerializer(serializers.Serializer):
    items = SavedFilterSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class SavedFilterResponseSerializer(serializers.Serializer):
    savedFilter = SavedFilterSerializer()
    requestId = serializers.CharField(allow_blank=True)


class RecordBulkDeleteResponseSerializer(serializers.Serializer):
    requested = serializers.IntegerField()
    succeeded = serializers.IntegerField()
    failed = serializers.IntegerField()
    results = RecordBulkResultSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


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


class RecordQueryRequestSerializer(serializers.Serializer):
    filter = serializers.JSONField(required=False, allow_null=True)
    search = serializers.CharField(required=False, allow_null=True)
    sort = serializers.ListField(required=False)
    select = serializers.ListField(child=serializers.CharField(), required=False)
    pageSize = serializers.IntegerField(required=False)
    cursor = serializers.CharField(required=False, allow_null=True)
    relationshipDepth = serializers.IntegerField(required=False)


class RecordExportRequestSerializer(serializers.Serializer):
    mode = serializers.ChoiceField(choices=("selected", "filtered", "all"), required=False)
    recordIds = serializers.ListField(child=serializers.UUIDField(), required=False)
    query = serializers.DictField(required=False)


class ExportArtifactSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    entityId = serializers.UUIDField()
    status = serializers.CharField()
    rowCount = serializers.IntegerField()
    expiresAt = serializers.DateTimeField()
    createdAt = serializers.DateTimeField()
    requestId = serializers.CharField(allow_blank=True)


class RecordQueryItemSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    recordVersion = serializers.IntegerField()
    schemaVersionId = serializers.UUIDField()
    data = serializers.DictField()
    lookups = serializers.DictField(required=False)


class SchemaReadSerializer(serializers.Serializer):
    entityId = serializers.UUIDField()
    schemaVersionId = serializers.UUIDField()
    current = serializers.BooleanField()
    formatVersion = serializers.IntegerField()
    fields = serializers.ListField(child=serializers.DictField())
    readsDuringMigration = serializers.CharField()
    canExport = serializers.BooleanField()
    requestId = serializers.CharField(allow_blank=True)


class RecordQueryResponseSerializer(serializers.Serializer):
    items = RecordQueryItemSerializer(many=True)
    total = serializers.IntegerField()
    pageSize = serializers.IntegerField()
    hasMore = serializers.BooleanField()
    nextCursor = serializers.CharField(allow_null=True)
    requestId = serializers.CharField(allow_blank=True)


class LookupItemSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    label = serializers.CharField(allow_null=True)
    missing = serializers.BooleanField()


class LookupSearchResponseSerializer(serializers.Serializer):
    items = LookupItemSerializer(many=True)
    pageSize = serializers.IntegerField()
    hasMore = serializers.BooleanField()
    nextCursor = serializers.CharField(allow_null=True)
    requestId = serializers.CharField(allow_blank=True)


class ImportMappingColumnSerializer(serializers.Serializer):
    header = serializers.CharField()
    fieldId = serializers.UUIDField()


class ImportMappingSerializer(serializers.Serializer):
    formatVersion = serializers.IntegerField()
    columns = ImportMappingColumnSerializer(many=True)


class ImportableFieldSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    alias = serializers.CharField()
    label = serializers.CharField()
    fieldType = serializers.CharField()


class ImportRowErrorSerializer(serializers.Serializer):
    row = serializers.IntegerField()
    header = serializers.CharField(allow_null=True)
    fieldId = serializers.UUIDField(allow_null=True)
    message = serializers.CharField()


class ImportDuplicateCandidateSerializer(serializers.Serializer):
    row = serializers.IntegerField()
    header = serializers.CharField(allow_null=True)
    fieldId = serializers.UUIDField()
    kind = serializers.CharField()
    otherRow = serializers.IntegerField(required=False)


class ImportValidationSerializer(serializers.Serializer):
    validRowCount = serializers.IntegerField()
    invalidRowCount = serializers.IntegerField()
    errorCount = serializers.IntegerField()
    errors = ImportRowErrorSerializer(many=True)
    errorsTruncated = serializers.BooleanField()
    duplicateCandidateCount = serializers.IntegerField()
    duplicateCandidates = ImportDuplicateCandidateSerializer(many=True)
    recordsCommitted = serializers.BooleanField()


class ImportPolicySerializer(serializers.Serializer):
    formatVersion = serializers.IntegerField()
    writeMode = serializers.CharField()
    upsert = serializers.BooleanField()
    matchingKey = serializers.CharField(allow_null=True)
    uniqueCollision = serializers.CharField()
    atomicity = serializers.CharField()
    partialMode = serializers.BooleanField()
    previewUploadIdempotency = serializers.CharField()
    mappingUpdate = serializers.CharField()
    commitIdempotency = serializers.CharField()
    commitRetry = serializers.CharField()


class ImportPreviewSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    organizationId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    schemaVersionId = serializers.UUIDField()
    filename = serializers.CharField()
    format = serializers.CharField()
    encoding = serializers.CharField(allow_null=True)
    status = serializers.CharField()
    byteSize = serializers.IntegerField()
    rowCount = serializers.IntegerField()
    headers = serializers.ListField(child=serializers.CharField())
    previewRows = serializers.ListField(child=serializers.ListField(child=serializers.CharField()))
    mapping = ImportMappingSerializer(allow_null=True)
    suggestedMapping = ImportMappingSerializer(allow_null=True)
    unmappedHeaders = serializers.ListField(child=serializers.CharField())
    importableFields = ImportableFieldSerializer(many=True)
    expiresAt = serializers.DateTimeField()
    createdAt = serializers.DateTimeField()
    updatedAt = serializers.DateTimeField()
    recordsCommitted = serializers.BooleanField()
    validation = ImportValidationSerializer(allow_null=True)
    policy = ImportPolicySerializer()
    requestId = serializers.CharField(allow_blank=True)


class ImportPreviewMappingUpdateSerializer(serializers.Serializer):
    mapping = ImportMappingSerializer()


class ImportCommitSerializer(serializers.Serializer):
    schemaVersionId = serializers.UUIDField(required=False)


class ImportJobSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    organizationId = serializers.UUIDField()
    previewId = serializers.UUIDField()
    entityId = serializers.UUIDField()
    schemaVersionId = serializers.UUIDField()
    status = serializers.CharField()
    statusUrl = serializers.CharField()
    batchSize = serializers.IntegerField()
    rowCount = serializers.IntegerField()
    processedCount = serializers.IntegerField()
    createdCount = serializers.IntegerField()
    errorCount = serializers.IntegerField()
    retryable = serializers.BooleanField()
    lastError = serializers.CharField(allow_null=True)
    recordsCommitted = serializers.BooleanField()
    createdAt = serializers.DateTimeField()
    updatedAt = serializers.DateTimeField()
    startedAt = serializers.DateTimeField(allow_null=True)
    finishedAt = serializers.DateTimeField(allow_null=True)
    expiresAt = serializers.DateTimeField()
    requestId = serializers.CharField(allow_blank=True)

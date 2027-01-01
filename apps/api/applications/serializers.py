from rest_framework import serializers


class ApplicationSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    organizationId = serializers.UUIDField()
    workspaceId = serializers.UUIDField()
    name = serializers.CharField()
    slug = serializers.SlugField()
    description = serializers.CharField(allow_blank=True)
    icon = serializers.CharField(allow_blank=True)
    status = serializers.CharField()
    draftRevision = serializers.IntegerField()
    activeVersionId = serializers.UUIDField(allow_null=True)


class ApplicationCreateSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=120)
    slug = serializers.SlugField(max_length=63, required=False, allow_blank=False)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    icon = serializers.CharField(max_length=64, required=False, allow_blank=True, default="")


class ApplicationUpdateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    name = serializers.CharField(max_length=120, required=False)
    description = serializers.CharField(required=False, allow_blank=True)
    icon = serializers.CharField(max_length=64, required=False, allow_blank=True)

    def validate(self, attrs: dict) -> dict:
        if not any(field in attrs for field in ("name", "description", "icon")):
            raise serializers.ValidationError("Provide a name, description or icon to update.")
        return attrs


class ApplicationResponseSerializer(serializers.Serializer):
    application = ApplicationSerializer()
    requestId = serializers.CharField(allow_blank=True)


class ApplicationListSerializer(serializers.Serializer):
    applications = ApplicationSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class RuntimeApplicationSummarySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    slug = serializers.SlugField()
    name = serializers.CharField()
    description = serializers.CharField(allow_blank=True)
    icon = serializers.CharField(allow_blank=True)
    applicationVersionId = serializers.UUIDField()


class RuntimeApplicationListSerializer(serializers.Serializer):
    applications = RuntimeApplicationSummarySerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class RuntimeNavigationItemSerializer(serializers.Serializer):
    label = serializers.CharField()
    order = serializers.IntegerField()
    entityId = serializers.UUIDField(allow_null=True)
    viewId = serializers.UUIDField(allow_null=True)


class RuntimeApplicationSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    applicationVersionId = serializers.UUIDField()
    slug = serializers.SlugField()
    name = serializers.CharField()
    description = serializers.CharField(allow_blank=True)
    icon = serializers.CharField(allow_blank=True)
    navigation = RuntimeNavigationItemSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class NavigationItemSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    applicationId = serializers.UUIDField()
    label = serializers.CharField()
    sortOrder = serializers.IntegerField()
    targetEntityId = serializers.UUIDField(allow_null=True)
    targetViewId = serializers.UUIDField(allow_null=True)


class NavigationItemCreateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    label = serializers.CharField(max_length=120)
    sortOrder = serializers.IntegerField(min_value=0, required=False)
    targetEntityId = serializers.UUIDField(required=False, allow_null=True)
    targetViewId = serializers.UUIDField(required=False, allow_null=True)


class NavigationItemUpdateSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    label = serializers.CharField(max_length=120, required=False)
    sortOrder = serializers.IntegerField(min_value=0, required=False)
    targetEntityId = serializers.UUIDField(required=False, allow_null=True)
    targetViewId = serializers.UUIDField(required=False, allow_null=True)

    def validate(self, attrs: dict) -> dict:
        if not any(
            field in attrs for field in ("label", "sortOrder", "targetEntityId", "targetViewId")
        ):
            raise serializers.ValidationError(
                "Provide a label, order or entity/view reference to update."
            )
        return attrs


class NavigationReorderSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    itemIds = serializers.ListField(child=serializers.UUIDField(), allow_empty=True)


class NavigationDeleteSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)


class NavigationListSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    items = NavigationItemSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class NavigationItemResponseSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    item = NavigationItemSerializer()
    requestId = serializers.CharField(allow_blank=True)


class NavigationDeleteResponseSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    requestId = serializers.CharField(allow_blank=True)


class DraftValidationIssueSerializer(serializers.Serializer):
    path = serializers.CharField()
    code = serializers.CharField()
    message = serializers.CharField()


class DraftValidationSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    valid = serializers.BooleanField()
    issues = DraftValidationIssueSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class SchemaChangeSerializer(serializers.Serializer):
    entityId = serializers.UUIDField()
    fieldId = serializers.UUIDField()
    kind = serializers.CharField()
    classification = serializers.CharField()
    reason = serializers.CharField()


class SchemaChangeReportSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    classification = serializers.CharField()
    compatible = serializers.BooleanField()
    changes = SchemaChangeSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class MigrationPreviewRequestSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)


class MigrationIssueSerializer(serializers.Serializer):
    entityId = serializers.UUIDField()
    fieldId = serializers.CharField()
    code = serializers.CharField()
    count = serializers.IntegerField()
    message = serializers.CharField()


class MigrationBackfillSerializer(serializers.Serializer):
    entityId = serializers.UUIDField()
    fieldId = serializers.CharField()
    action = serializers.CharField()
    count = serializers.IntegerField()
    reason = serializers.CharField()


class MigrationPreviewSerializer(serializers.Serializer):
    previewId = serializers.UUIDField()
    applicationId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    classification = serializers.CharField()
    compatible = serializers.BooleanField()
    approved = serializers.BooleanField()
    checksum = serializers.CharField()
    impactedRecordCount = serializers.IntegerField()
    invalidRowCount = serializers.IntegerField()
    scannedRecordCount = serializers.IntegerField()
    changes = SchemaChangeSerializer(many=True)
    issues = MigrationIssueSerializer(many=True)
    suggestedBackfill = MigrationBackfillSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class ApplicationPublishSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)


class ApplicationVersionSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    applicationId = serializers.UUIDField()
    sequence = serializers.IntegerField()
    sourceDraftRevision = serializers.IntegerField()
    checksum = serializers.CharField()
    publishedAt = serializers.DateTimeField()


class ApplicationPublishResponseSerializer(serializers.Serializer):
    application = ApplicationSerializer()
    version = ApplicationVersionSerializer()
    requestId = serializers.CharField(allow_blank=True)


class ApplicationVersionListSerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    versions = ApplicationVersionSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class ApplicationLifecycleSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)


class ApplicationRollbackSerializer(serializers.Serializer):
    expectedDraftRevision = serializers.IntegerField(min_value=1)
    versionId = serializers.UUIDField()


class ApplicationPreviewFieldSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    label = serializers.CharField()
    fieldType = serializers.CharField()
    sampleValue = serializers.JSONField(allow_null=True, required=False)

    def to_representation(self, instance: dict) -> dict:
        payload = super().to_representation(instance)
        if "sampleValue" not in instance:
            payload.pop("sampleValue", None)
        return payload


class ApplicationPreviewRecordSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    recordVersion = serializers.IntegerField()
    data = serializers.JSONField()


class ApplicationPreviewEntitySerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    alias = serializers.SlugField()
    fields = ApplicationPreviewFieldSerializer(many=True)
    records = ApplicationPreviewRecordSerializer(many=True)


class ApplicationPreviewSerializer(serializers.Serializer):
    formatVersion = serializers.IntegerField()
    applicationId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    mode = serializers.ChoiceField(choices=("synthetic", "live"))
    mutatesLiveRecords = serializers.BooleanField()
    entities = ApplicationPreviewEntitySerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class MigrationReconciliationSerializer(serializers.Serializer):
    activeVersionId = serializers.UUIDField(allow_null=True)
    liveRecordCount = serializers.IntegerField()
    uniqueReservationCount = serializers.IntegerField()
    schemaPinMismatchCount = serializers.IntegerField()
    uniqueMismatchCount = serializers.IntegerField()
    recoverable = serializers.BooleanField()


class MigrationRunSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    applicationId = serializers.UUIDField()
    previewId = serializers.UUIDField()
    draftRevision = serializers.IntegerField()
    status = serializers.ChoiceField(choices=("running", "succeeded", "failed"))
    progress = serializers.IntegerField()
    executedById = serializers.UUIDField(allow_null=True)
    previewedById = serializers.UUIDField(allow_null=True)
    approvedById = serializers.UUIDField(allow_null=True)
    sourceVersionId = serializers.UUIDField(allow_null=True)
    publishedVersionId = serializers.UUIDField(allow_null=True)
    impactedRecordCount = serializers.IntegerField()
    invalidRowCount = serializers.IntegerField()
    scannedRecordCount = serializers.IntegerField()
    failureCode = serializers.CharField(allow_null=True)
    failureMessage = serializers.CharField(allow_null=True)
    reconciliation = MigrationReconciliationSerializer()
    startedAt = serializers.DateTimeField()
    finishedAt = serializers.DateTimeField(allow_null=True)


class MigrationHistorySerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    runs = MigrationRunSerializer(many=True)
    requestId = serializers.CharField(allow_blank=True)


class MigrationRunResponseSerializer(MigrationRunSerializer):
    requestId = serializers.CharField(allow_blank=True)


class MigrationRecoverySerializer(serializers.Serializer):
    applicationId = serializers.UUIDField()
    activeVersionId = serializers.UUIDField(allow_null=True)
    liveRecordCount = serializers.IntegerField()
    uniqueReservationCount = serializers.IntegerField()
    schemaPinMismatchCount = serializers.IntegerField()
    uniqueMismatchCount = serializers.IntegerField()
    recoverable = serializers.BooleanField()
    recoveryPolicy = serializers.CharField()
    irreversibleTransforms = serializers.ListField(child=serializers.CharField())
    requestId = serializers.CharField(allow_blank=True)

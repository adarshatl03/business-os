from django.urls import path

from records.views import (
    EntityDeletedRecordCollectionView,
    EntityRecordCollectionView,
    EntityRecordDetailView,
    EntityRecordHistoryView,
    EntityRecordRestoreView,
)

urlpatterns = [
    path(
        "organizations/<uuid:organization_id>/entities/<uuid:entity_id>/records",
        EntityRecordCollectionView.as_view(),
        name="organization-entity-records",
    ),
    path(
        "organizations/<uuid:organization_id>/entities/<uuid:entity_id>/records/deleted",
        EntityDeletedRecordCollectionView.as_view(),
        name="organization-entity-records-deleted",
    ),
    path(
        "organizations/<uuid:organization_id>/records/<uuid:record_id>",
        EntityRecordDetailView.as_view(),
        name="organization-record-detail",
    ),
    path(
        "organizations/<uuid:organization_id>/records/<uuid:record_id>/history",
        EntityRecordHistoryView.as_view(),
        name="organization-record-history",
    ),
    path(
        "organizations/<uuid:organization_id>/records/<uuid:record_id>/restore",
        EntityRecordRestoreView.as_view(),
        name="organization-record-restore",
    ),
]

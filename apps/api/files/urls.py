from django.urls import path

from files.attachment_views import RecordAttachmentListView, RecordAttachmentUnlinkView
from files.download_views import FileDownloadView, FileMetadataView
from files.views import FileUploadFinalizeView, FileUploadInitiateView

urlpatterns = [
    path(
        "organizations/<uuid:organization_id>/files/uploads",
        FileUploadInitiateView.as_view(),
        name="organization-file-uploads",
    ),
    path(
        "organizations/<uuid:organization_id>/files/<uuid:file_id>",
        FileMetadataView.as_view(),
        name="organization-file-metadata",
    ),
    path(
        "organizations/<uuid:organization_id>/files/<uuid:file_id>/download",
        FileDownloadView.as_view(),
        name="organization-file-download",
    ),
    path(
        "organizations/<uuid:organization_id>/files/<uuid:file_id>/finalize",
        FileUploadFinalizeView.as_view(),
        name="organization-file-finalize",
    ),
    path(
        "organizations/<uuid:organization_id>/records/<uuid:record_id>/attachments",
        RecordAttachmentListView.as_view(),
        name="organization-record-attachments",
    ),
    path(
        "organizations/<uuid:organization_id>/records/<uuid:record_id>/attachments/<uuid:attachment_id>",
        RecordAttachmentUnlinkView.as_view(),
        name="organization-record-attachment-unlink",
    ),
]

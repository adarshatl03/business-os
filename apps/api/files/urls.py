from django.urls import path

from files.views import FileUploadFinalizeView, FileUploadInitiateView

urlpatterns = [
    path(
        "organizations/<uuid:organization_id>/files/uploads",
        FileUploadInitiateView.as_view(),
        name="organization-file-uploads",
    ),
    path(
        "organizations/<uuid:organization_id>/files/<uuid:file_id>/finalize",
        FileUploadFinalizeView.as_view(),
        name="organization-file-finalize",
    ),
]

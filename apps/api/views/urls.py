from django.urls import path

from views.runtime_views import RuntimeViewDetailView

urlpatterns = [
    path(
        (
            "organizations/<uuid:organization_id>/applications/<uuid:application_id>/"
            "views/<uuid:view_id>/runtime"
        ),
        RuntimeViewDetailView.as_view(),
        name="organization-application-view-runtime",
    ),
]

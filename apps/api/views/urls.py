from django.urls import path

from views.config_views import (
    ApplicationViewDetailView,
    DraftViewPreviewView,
    EntityViewCollectionView,
)
from views.runtime_views import RuntimeViewDetailView

urlpatterns = [
    path(
        (
            "organizations/<uuid:organization_id>/applications/<uuid:application_id>/"
            "entities/<uuid:entity_id>/views"
        ),
        EntityViewCollectionView.as_view(),
        name="organization-application-entity-views",
    ),
    path(
        (
            "organizations/<uuid:organization_id>/applications/<uuid:application_id>/"
            "views/<uuid:view_id>"
        ),
        ApplicationViewDetailView.as_view(),
        name="organization-application-view-detail",
    ),
    path(
        (
            "organizations/<uuid:organization_id>/applications/<uuid:application_id>/"
            "views/<uuid:view_id>/preview"
        ),
        DraftViewPreviewView.as_view(),
        name="organization-application-view-preview",
    ),
    path(
        (
            "organizations/<uuid:organization_id>/applications/<uuid:application_id>/"
            "views/<uuid:view_id>/runtime"
        ),
        RuntimeViewDetailView.as_view(),
        name="organization-application-view-runtime",
    ),
]

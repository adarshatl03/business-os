from django.urls import path

from applications.views import (
    ApplicationCollectionView,
    ApplicationDetailView,
    NavigationCollectionView,
    NavigationDetailView,
    NavigationReorderView,
)

urlpatterns = [
    path(
        "organizations/<uuid:organization_id>/applications",
        ApplicationCollectionView.as_view(),
        name="organization-applications",
    ),
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>",
        ApplicationDetailView.as_view(),
        name="organization-application-detail",
    ),
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/navigation",
        NavigationCollectionView.as_view(),
        name="organization-application-navigation",
    ),
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/navigation/reorder",
        NavigationReorderView.as_view(),
        name="organization-application-navigation-reorder",
    ),
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/navigation/<uuid:item_id>",
        NavigationDetailView.as_view(),
        name="organization-application-navigation-detail",
    ),
]

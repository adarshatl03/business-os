from django.urls import path

from entities.field_views import (
    EntityFieldCollectionView,
    EntityFieldDependenciesView,
    EntityFieldDetailView,
    EntityFieldReorderView,
    FieldOptionCollectionView,
    FieldOptionDetailView,
    FieldOptionReorderView,
)
from entities.views import EntityCollectionView, EntityDependenciesView, EntityDetailView

urlpatterns = [
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/entities",
        EntityCollectionView.as_view(),
        name="organization-application-entities",
    ),
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/entities/<uuid:entity_id>",
        EntityDetailView.as_view(),
        name="organization-application-entity-detail",
    ),
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/entities/<uuid:entity_id>/dependencies",
        EntityDependenciesView.as_view(),
        name="organization-application-entity-dependencies",
    ),
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/entities/<uuid:entity_id>/fields",
        EntityFieldCollectionView.as_view(),
        name="organization-application-entity-fields",
    ),
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/entities/<uuid:entity_id>/fields/reorder",
        EntityFieldReorderView.as_view(),
        name="organization-application-entity-fields-reorder",
    ),
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/entities/<uuid:entity_id>/fields/<uuid:field_id>",
        EntityFieldDetailView.as_view(),
        name="organization-application-entity-field-detail",
    ),
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/entities/<uuid:entity_id>/fields/<uuid:field_id>/dependencies",
        EntityFieldDependenciesView.as_view(),
        name="organization-application-entity-field-dependencies",
    ),
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/entities/<uuid:entity_id>/fields/<uuid:field_id>/options",
        FieldOptionCollectionView.as_view(),
        name="organization-application-entity-field-options",
    ),
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/entities/<uuid:entity_id>/fields/<uuid:field_id>/options/reorder",
        FieldOptionReorderView.as_view(),
        name="organization-application-entity-field-options-reorder",
    ),
    path(
        "organizations/<uuid:organization_id>/applications/<uuid:application_id>/entities/<uuid:entity_id>/fields/<uuid:field_id>/options/<uuid:option_id>",
        FieldOptionDetailView.as_view(),
        name="organization-application-entity-field-option-detail",
    ),
]
